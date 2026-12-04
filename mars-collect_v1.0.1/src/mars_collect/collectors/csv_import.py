"""Source MVP : import d'un CSV. Prouve aussi que l'interface Collector n'est pas taillée pour YouTube.

Colonnes : id, text (obligatoires) ; source, date (ISO 8601), type, author, parent_id (optionnelles).
Une ligne invalide est rejetée et listée avec son numéro, elle ne fait jamais planter l'import.
"""
from __future__ import annotations

import csv
from collections.abc import Iterator
from pathlib import Path

from ..base import Collector, RawRecord
from ..registry import register
from ..schema import DocType
from ..util import parse_dt

REQUIRED = ("id", "text")
MAX_LISTED_ERRORS = 50


@register
class CsvImportCollector(Collector):
    name = "csv_import"
    platform = "csv"
    capabilities = frozenset({"post", "comments", "replies", "transcripts", "timestamps"})
    tool_version = "1"

    def __init__(self, default_type: str = "comment") -> None:
        super().__init__()
        self.default_type = default_type

    def collect(self, target: str) -> Iterator[RawRecord]:
        path = Path(target)
        if not path.is_file():
            self.set_status(target, "not_found", "fichier introuvable")
            return
        errors: list[str] = []
        rejected = accepted = 0
        try:
            with path.open(encoding="utf-8-sig", newline="") as fh:
                reader = csv.DictReader(fh)
                missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
                if missing:
                    self.set_status(target, "error", f"colonnes manquantes: {', '.join(missing)}")
                    return
                for row in reader:
                    line = reader.line_num
                    problem = self._validate(row)
                    if problem:
                        rejected += 1
                        if len(errors) < MAX_LISTED_ERRORS:
                            errors.append(f"ligne {line}: {problem}")
                        continue
                    accepted += 1
                    yield RawRecord("csv", "row", target, self._clean(row), self.name, self.tool_version)
        except UnicodeDecodeError:
            self.set_status(target, "error", "encodage invalide : UTF-8 attendu", errors)
            return
        code = "invalid_rows" if rejected else "ok"
        self.set_status(target, code, f"{accepted} lignes acceptées, {rejected} rejetées", errors)

    def _validate(self, row: dict) -> str | None:
        if not (row.get("id") or "").strip():
            return "id manquant"
        if not (row.get("text") or "").strip():
            return "texte vide"
        dtype = (row.get("type") or "").strip() or self.default_type
        if dtype not in {t.value for t in DocType}:
            return f"type invalide ({dtype!r})"
        try:
            parse_dt(row.get("date"))
        except ValueError:
            return f"date invalide ({row.get('date')!r})"
        return None

    def _clean(self, row: dict) -> dict:
        out = {k: v for k, v in row.items() if k is not None}
        out["type"] = (row.get("type") or "").strip() or self.default_type
        out["date"] = parse_dt(row.get("date"))
        return out
