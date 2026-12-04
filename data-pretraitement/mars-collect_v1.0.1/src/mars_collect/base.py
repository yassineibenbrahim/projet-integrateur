"""Contrat commun à tous les collecteurs."""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import ClassVar

# Statuts terminaux : inutile de relancer la cible (checkpoint). Les autres sont rejouables.
TERMINAL_STATUSES = frozenset(
    {"ok", "comments_disabled", "no_captions", "captions_disabled", "not_found", "invalid_rows"}
)


@dataclass(frozen=True)
class RawRecord:
    """Donnée brute d'une plateforme, avant normalisation. Reste en mémoire, jamais écrite."""

    platform: str
    kind: str  # ex. "video", "comment", "reply", "transcript", "row"
    target: str
    payload: dict
    tool: str
    tool_version: str


@dataclass
class TargetStatus:
    code: str = "ok"
    detail: str = ""
    errors: list[str] = field(default_factory=list)


class Collector(ABC):
    name: ClassVar[str]
    platform: ClassVar[str]
    capabilities: ClassVar[frozenset[str]]
    tool_version: str = "n/a"

    def __init__(self) -> None:
        self.statuses: dict[str, TargetStatus] = {}
        self.exhausted = False  # vrai si le quota est épuisé : le pipeline saute les cibles restantes
        self.quota_used = 0

    @abstractmethod
    def collect(self, target: str) -> Iterator[RawRecord]:
        """Produit les enregistrements bruts d'une cible, un par un (jamais une liste complète)."""

    def set_status(self, target: str, code: str, detail: str = "", errors: list[str] | None = None):
        self.statuses[target] = TargetStatus(code, detail, errors or [])
