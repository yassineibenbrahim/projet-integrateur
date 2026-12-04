"""Schéma commun : le contrat entre la collecte, le NLP, les exports et le front."""
from __future__ import annotations

import re
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

SCHEMA_VERSION = "1.0"
DOC_ID_RE = re.compile(r"^[a-z0-9_]+:[a-z_]+:\S+$")


class DocType(str, Enum):
    POST = "post"  # titre + description d'une vidéo, ou message d'un fil
    TRANSCRIPT = "transcript"  # discours oral transcrit
    COMMENT = "comment"  # commentaire de premier niveau
    REPLY = "reply"  # réponse à un commentaire


class Document(BaseModel):
    """Un texte à analyser. Aucun identifiant brut : `author_pseudo` est un HMAC."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = SCHEMA_VERSION
    doc_id: str  # "<plateforme>:<type>:<id externe>", stable -> idempotence
    source: str  # plateforme ou fichier d'origine (ex. "youtube")
    type: DocType
    text: str
    author_pseudo: str | None = None  # None si l'auteur est inconnu (jamais un faux "anonyme")
    date: datetime | None = None
    parent_id: str | None = None  # doc_id du parent : reconstitue le fil
    collected_at: datetime
    tool: str  # outil de collecte (ex. "youtube_api")
    tool_version: str
    metadata: dict[str, Any] = Field(default_factory=dict)  # champs propres à la plateforme

    @field_validator("text")
    @classmethod
    def _text_not_empty(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("texte vide")
        return v

    @field_validator("doc_id")
    @classmethod
    def _doc_id_format(cls, v: str) -> str:
        if not DOC_ID_RE.match(v):
            raise ValueError(f"doc_id invalide: {v!r} (attendu plateforme:type:id)")
        return v

    @field_validator("author_pseudo")
    @classmethod
    def _pseudo_format(cls, v: str | None) -> str | None:
        if v is not None and not v.startswith("actor_"):
            raise ValueError("author_pseudo doit être un pseudonyme (préfixe actor_)")
        return v
