from __future__ import annotations

import html

from ..base import RawRecord
from ..schema import DocType
from ..util import parse_dt, to_int
from . import Candidate, NormalizeError, normalizer

P = "youtube"


@normalizer(P, "video")
def video(raw: RawRecord) -> Candidate:
    p = raw.payload
    sn, st = p.get("snippet", {}), p.get("statistics", {})
    vid = p.get("id")
    if not vid:
        raise NormalizeError("vidéo sans id")
    title, desc = html.unescape(sn.get("title", "")), html.unescape(sn.get("description", ""))
    return Candidate(
        source=P,
        type=DocType.POST,
        ext_id=vid,
        text=f"{title}\n\n{desc}".strip(),
        author_raw=sn.get("channelId"),
        date=parse_dt(sn.get("publishedAt")),
        metadata={  # pas de titre ni de nom de chaîne ici : ce serait de la PII non traitée
            "video_id": vid,
            "tags": sn.get("tags", []),
            "language": sn.get("defaultLanguage") or sn.get("defaultAudioLanguage"),
            "view_count": to_int(st.get("viewCount")),
            "like_count": to_int(st.get("likeCount")),
            "comment_count": to_int(st.get("commentCount")),
        },
    )


def _comment_fields(c: dict) -> tuple[str, dict]:
    sn = c.get("snippet", {})
    text = sn.get("textDisplay") or sn.get("textOriginal") or ""
    return html.unescape(text), sn


@normalizer(P, "comment")
def comment(raw: RawRecord) -> Candidate:
    thread = raw.payload
    top = thread.get("snippet", {}).get("topLevelComment", {})
    cid = top.get("id") or thread.get("id")
    if not cid:
        raise NormalizeError("commentaire sans id")
    text, sn = _comment_fields(top)
    vid = thread["snippet"].get("videoId") or raw.target
    return Candidate(
        source=P,
        type=DocType.COMMENT,
        ext_id=cid,
        text=text,
        author_raw=(sn.get("authorChannelId") or {}).get("value"),
        date=parse_dt(sn.get("publishedAt")),
        parent=(DocType.POST, vid),
        metadata={
            "video_id": vid,
            "like_count": to_int(sn.get("likeCount")),
            "reply_count": to_int(thread["snippet"].get("totalReplyCount")),
        },
    )


@normalizer(P, "reply")
def reply(raw: RawRecord) -> Candidate:
    c = raw.payload
    if not c.get("id"):
        raise NormalizeError("réponse sans id")
    text, sn = _comment_fields(c)
    parent = sn.get("parentId")
    if not parent:
        raise NormalizeError("réponse sans parentId")
    return Candidate(
        source=P,
        type=DocType.REPLY,
        ext_id=c["id"],
        text=text,
        author_raw=(sn.get("authorChannelId") or {}).get("value"),
        date=parse_dt(sn.get("publishedAt")),
        parent=(DocType.COMMENT, parent),
        metadata={"video_id": raw.target, "like_count": to_int(sn.get("likeCount"))},
    )


@normalizer(P, "transcript")
def transcript(raw: RawRecord) -> Candidate:
    p = raw.payload
    return Candidate(
        source=P,
        type=DocType.TRANSCRIPT,
        ext_id=p["video_id"],
        text=p["text"],
        parent=(DocType.POST, p["video_id"]),
        metadata={
            "video_id": p["video_id"],
            "language": p.get("language"),
            "is_generated": p.get("is_generated"),
            "segments": p.get("segments"),
            "duration_s": p.get("duration_s"),
        },
    )
