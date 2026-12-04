"""Normalizers : convertissent un RawRecord (forme propre à la plateforme) en Candidate.

Ajouter une plateforme = ajouter un fichier ici avec des fonctions décorées par @normalizer.
Le Candidate contient encore l'identifiant brut de l'auteur : il ne quitte jamais la mémoire,
le pipeline le remplace par un pseudonyme avant toute écriture.
"""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime

from ..base import RawRecord
from ..schema import DocType


class NormalizeError(ValueError):
    pass


@dataclass
class Candidate:
    """Identifiants externes BRUTS : le pipeline les transforme (hachage) avant toute écriture."""

    source: str
    type: DocType
    ext_id: str
    text: str
    author_raw: str | None = None
    date: datetime | None = None
    parent: tuple[DocType, str] | None = None  # (type, identifiant externe) du parent
    metadata: dict = field(default_factory=dict)


Normalizer = Callable[[RawRecord], Candidate]
_NORMALIZERS: dict[tuple[str, str], Normalizer] = {}


def normalizer(platform: str, kind: str):
    def deco(fn: Normalizer) -> Normalizer:
        _NORMALIZERS[(platform, kind)] = fn
        return fn

    return deco


def normalize(raw: RawRecord) -> Candidate:
    from . import csv_rows, youtube  # noqa: F401  (enregistre les normalizers)

    fn = _NORMALIZERS.get((raw.platform, raw.kind))
    if fn is None:
        raise NormalizeError(f"pas de normalizer pour {raw.platform}/{raw.kind}")
    return fn(raw)


_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def clean_text(text: str) -> str:
    """Nettoyage minimal et sûr : Unicode NFC, espaces. Les émojis et la ponctuation sont conservés
    (ce sont des signaux faibles) ; le prétraitement NLP (algospeak, casse) vient plus tard."""
    text = unicodedata.normalize("NFC", text)
    text = _CONTROL.sub("", text.replace("\r\n", "\n").replace("\r", "\n"))
    text = re.sub(r"[ \t\u00a0]+", " ", text)
    text = re.sub(r" ?\n ?", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
