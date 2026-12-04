from __future__ import annotations

import re

from ..base import RawRecord
from ..schema import DocType
from ..util import slug
from . import Candidate, NormalizeError, normalizer

_WS = re.compile(r"\s+")

# Parent d'un document CSV : le type du parent se déduit du type de l'enfant.
_PARENT_TYPE = {
    DocType.REPLY: DocType.COMMENT,
    DocType.COMMENT: DocType.POST,
    DocType.TRANSCRIPT: DocType.POST,
}


@normalizer("csv", "row")
def row(raw: RawRecord) -> Candidate:
    p = raw.payload
    source = slug(p.get("source"))
    try:
        dtype = DocType(p["type"])
    except (KeyError, ValueError):
        raise NormalizeError(f"type invalide: {p.get('type')!r}") from None
    ext = _WS.sub("_", str(p["id"]).strip())
    parent = _WS.sub("_", (p.get("parent_id") or "").strip())
    parent_ref = (_PARENT_TYPE.get(dtype, DocType.POST), parent) if parent else None
    return Candidate(
        source=source,
        type=dtype,
        ext_id=ext,
        text=p["text"],
        author_raw=(p.get("author") or "").strip() or None,
        date=p.get("date"),
        parent=parent_ref,
        metadata={},
    )
