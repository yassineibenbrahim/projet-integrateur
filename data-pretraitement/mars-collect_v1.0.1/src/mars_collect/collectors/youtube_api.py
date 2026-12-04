"""Collecteur YouTube Data API v3 : métadonnées de la vidéo, commentaires et réponses.

Quota (par défaut 10 000 unités/jour) : videos.list, commentThreads.list et comments.list coûtent
1 unité par appel. On n'utilise PAS search.list (100 unités) : les vidéos viennent d'une liste figée.
La clé API passe dans la requête : elle n'est jamais journalisée (les erreurs n'exposent que le type).
"""
from __future__ import annotations

import time
from collections.abc import Callable, Iterator

import httpx

from ..base import Collector, RawRecord
from ..registry import register

API_BASE = "https://www.googleapis.com/youtube/v3"
COST = {"videos": 1, "commentThreads": 1, "comments": 1}
QUOTA_REASONS = {"quotaExceeded", "dailyLimitExceeded"}
RETRY_STATUS = {429, 500, 502, 503, 504}


class YouTubeApiError(Exception):
    pass


class QuotaExceeded(YouTubeApiError):
    pass


class CommentsDisabled(YouTubeApiError):
    pass


class VideoNotFound(YouTubeApiError):
    pass


def _reason(resp: httpx.Response) -> str:
    try:
        return resp.json()["error"]["errors"][0]["reason"]
    except (ValueError, KeyError, IndexError, TypeError):
        return ""


@register
class YouTubeApiCollector(Collector):
    name = "youtube_api"
    platform = "youtube"
    capabilities = frozenset({"post", "comments", "replies", "threads", "timestamps"})
    tool_version = "v3"

    def __init__(
        self,
        api_key: str,
        max_comments: int | None = None,
        include_replies: bool = True,
        quota_budget: int = 9000,  # marge sous les 10 000 unités quotidiennes par défaut
        page_size: int = 100,
        max_retries: int = 3,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        super().__init__()
        if not api_key:
            raise ValueError("clé API YouTube absente (variable d'environnement)")
        self._key = api_key
        self.max_comments = max_comments
        self.include_replies = include_replies
        self.quota_budget = quota_budget
        self.page_size = min(page_size, 100)
        self.max_retries = max_retries
        self._sleep = sleep
        self._client = httpx.Client(transport=transport, timeout=30.0)

    # -- accès HTTP -------------------------------------------------------------------------
    def _get(self, resource: str, params: dict) -> dict:
        cost = COST[resource]
        if self.quota_used + cost > self.quota_budget:
            self.exhausted = True
            raise QuotaExceeded("budget de quota local atteint")
        for attempt in range(self.max_retries + 1):
            try:
                resp = self._client.get(f"{API_BASE}/{resource}", params={**params, "key": self._key})
            except httpx.TransportError as exc:
                if attempt == self.max_retries:
                    raise YouTubeApiError(f"réseau: {type(exc).__name__}") from None
                self._sleep(2**attempt)
                continue
            self.quota_used += cost  # toute requête coûte au moins 1 unité, même en erreur
            if resp.status_code == 200:
                return resp.json()
            reason = _reason(resp)
            if resp.status_code == 403 and reason in QUOTA_REASONS:
                self.exhausted = True
                raise QuotaExceeded(reason)
            if resp.status_code == 403 and reason == "commentsDisabled":
                raise CommentsDisabled(reason)
            if resp.status_code == 404 or reason in {"videoNotFound", "notFound"}:
                raise VideoNotFound(reason or "404")
            if resp.status_code in RETRY_STATUS and attempt < self.max_retries:
                self._sleep(2**attempt)
                continue
            raise YouTubeApiError(f"HTTP {resp.status_code} {reason}".strip())
        raise YouTubeApiError("échec après tentatives")  # pragma: no cover

    # -- collecte ---------------------------------------------------------------------------
    def collect(self, target: str) -> Iterator[RawRecord]:
        video_id = target
        rec = lambda kind, payload: RawRecord(  # noqa: E731
            "youtube", kind, video_id, payload, self.name, self.tool_version
        )
        try:
            data = self._get("videos", {"part": "snippet,statistics", "id": video_id})
            items = data.get("items", [])
            if not items:
                self.set_status(target, "not_found", "vidéo introuvable ou privée")
                return
            yield rec("video", items[0])

            count, page, limit_hit = 0, None, False
            while not limit_hit:
                params = {
                    "part": "snippet,replies",
                    "videoId": video_id,
                    "maxResults": self.page_size,
                    "textFormat": "plainText",
                    "order": "time",
                }
                if page:
                    params["pageToken"] = page
                data = self._get("commentThreads", params)
                for thread in data.get("items", []):
                    if self.max_comments is not None and count >= self.max_comments:
                        limit_hit = True
                        break
                    count += 1
                    yield rec("comment", thread)
                    if self.include_replies:
                        for reply in self._replies(thread, video_id):
                            yield rec("reply", reply)
                page = data.get("nextPageToken")
                if not page:
                    break
            detail = f"{count} commentaires" + (" (limite max_comments atteinte)" if limit_hit else "")
            self.set_status(target, "ok", detail)
        except CommentsDisabled:
            self.set_status(target, "comments_disabled", "commentaires désactivés sur cette vidéo")
        except VideoNotFound:
            self.set_status(target, "not_found", "vidéo introuvable")
        except QuotaExceeded as exc:
            self.set_status(target, "quota_exceeded", str(exc))
        except YouTubeApiError as exc:
            self.set_status(target, "error", str(exc))

    def _replies(self, thread: dict, video_id: str) -> Iterator[dict]:
        """Réponses d'un fil : celles déjà incluses si complètes, sinon comments.list paginé."""
        total = thread.get("snippet", {}).get("totalReplyCount", 0)
        if not total:
            return
        inline = thread.get("replies", {}).get("comments", [])
        if len(inline) >= total:
            yield from inline
            return
        page = None
        while True:
            params = {
                "part": "snippet",
                "parentId": thread["id"],
                "maxResults": self.page_size,
                "textFormat": "plainText",
            }
            if page:
                params["pageToken"] = page
            data = self._get("comments", params)
            yield from data.get("items", [])
            page = data.get("nextPageToken")
            if not page:
                return
