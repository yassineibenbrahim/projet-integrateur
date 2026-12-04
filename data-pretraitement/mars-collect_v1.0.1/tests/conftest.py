"""Réponses simulées de l'API YouTube : aucun test ne touche le réseau."""
from __future__ import annotations

import httpx
import pytest

from mars_collect.privacy import PrivacyGuard

ENV = {"MARS_ANONYMIZATION_SALT": "sel-de-test-0123456789abcdef", "YOUTUBE_API_KEY": "cle-factice"}
CHANNEL_RAW = "UCrawChannelIdCreator"
AUTHOR_RAW = "UCrawAuthorIdAlice"


def video_item(vid="vid1", channel=CHANNEL_RAW):
    return {
        "id": vid,
        "snippet": {
            "title": "Titre &amp; test",
            "description": "Contactez-moi : createur@example.org https://example.org",
            "channelId": channel,
            "channelTitle": "Nom Réel Du Créateur",
            "publishedAt": "2026-10-30T08:00:00Z",
            "tags": ["test", "@handle_tag"],
        },
        "statistics": {"viewCount": "1200", "likeCount": "50", "commentCount": "3"},
    }


def thread_item(cid, text, vid="vid1", author=AUTHOR_RAW, replies=(), total=None):
    item = {
        "id": cid,
        "snippet": {
            "videoId": vid,
            "totalReplyCount": len(replies) if total is None else total,
            "topLevelComment": {
                "id": cid,
                "snippet": {
                    "textDisplay": text,
                    "authorDisplayName": "Alice Réelle",
                    "authorChannelId": {"value": author},
                    "publishedAt": "2026-10-31T09:00:00Z",
                    "likeCount": 4,
                },
            },
        },
    }
    if replies:
        item["replies"] = {"comments": list(replies)}
    return item


def reply_item(rid, parent, text, author="UCrawAuthorIdBob"):
    return {
        "id": rid,
        "snippet": {
            "parentId": parent,
            "textDisplay": text,
            "authorChannelId": {"value": author},
            "publishedAt": "2026-10-31T10:00:00Z",
            "likeCount": 1,
        },
    }


class FakeYouTube:
    """Imite videos.list, commentThreads.list (paginé) et comments.list."""

    def __init__(self, videos=None, threads=None, replies=None, disabled=(), quota_after=None, flaky=0):
        self.videos = videos or {}
        self.threads = threads or {}  # video_id -> liste de pages (liste d'items)
        self.replies = replies or {}  # parent_id -> liste de réponses
        self.disabled, self.quota_after, self.flaky = set(disabled), quota_after, flaky
        self.calls = []

    def _error(self, status, reason):
        return httpx.Response(status, json={"error": {"errors": [{"reason": reason}]}})

    def __call__(self, request: httpx.Request) -> httpx.Response:
        resource = request.url.path.rsplit("/", 1)[-1]
        q = dict(request.url.params)
        self.calls.append(resource)
        if self.flaky > 0:
            self.flaky -= 1
            return httpx.Response(503, json={})
        if self.quota_after is not None and len(self.calls) > self.quota_after:
            return self._error(403, "quotaExceeded")
        if resource == "videos":
            item = self.videos.get(q["id"])
            return httpx.Response(200, json={"items": [item] if item else []})
        if resource == "commentThreads":
            vid = q["videoId"]
            if vid in self.disabled:
                return self._error(403, "commentsDisabled")
            pages = self.threads.get(vid, [[]])
            idx = int(q.get("pageToken", "p0")[1:])
            body = {"items": pages[idx]}
            if idx + 1 < len(pages):
                body["nextPageToken"] = f"p{idx + 1}"
            return httpx.Response(200, json=body)
        if resource == "comments":
            return httpx.Response(200, json={"items": self.replies.get(q["parentId"], [])})
        return self._error(404, "notFound")


@pytest.fixture
def env():
    return dict(ENV)


@pytest.fixture
def no_sleep():
    return lambda s: None


def read_jsonl(path):
    import json

    return [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]


_GUARD = PrivacyGuard(ENV["MARS_ANONYMIZATION_SALT"])


def did(platform: str, dtype: str, ext_id: str) -> str:
    """doc_id attendu avec la politique par défaut (identifiants externes hachés)."""
    return f"{platform}:{dtype}:{_GUARD.item_ref(platform, ext_id)}"
