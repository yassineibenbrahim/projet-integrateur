from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Technique:
    id: str
    name: str
    description: str
    phase: str
    tactic_id: str
    tactic_name: str
    sections: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class Post:
    id: str
    text: str
    author: str | None = None
    timestamp: str | None = None
    source: str | None = None


@dataclass
class Hit:
    id: str
    name: str
    phase: str
    tactic_id: str
    tactic_name: str
    evidence: str
    start: int
    end: int
    confidence: float
    cues: list[str] = field(default_factory=list)
    kind: str = "dima"

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "phase": self.phase,
            "tactic_id": self.tactic_id,
            "tactic_name": self.tactic_name,
            "evidence": self.evidence,
            "start": self.start,
            "end": self.end,
            "confidence": self.confidence,
            "cues": self.cues,
        }
