"""Écriture JSONL idempotente (une ligne par document) et points de reprise."""
from __future__ import annotations

import json
from pathlib import Path

from .schema import Document


class CorpusWriter:
    """Ajoute des documents à un fichier JSONL. Relancer ne crée pas de doublons (doc_id unique)."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._ids: set[str] = set()
        self._fh = None

    def __enter__(self) -> "CorpusWriter":
        self.path.parent.mkdir(parents=True, exist_ok=True)
        needs_newline = False
        if self.path.exists():
            with self.path.open(encoding="utf-8") as fh:
                for line in fh:
                    try:
                        self._ids.add(json.loads(line)["doc_id"])
                    except (ValueError, KeyError):
                        continue  # ligne tronquée par un arrêt brutal : ignorée
            with self.path.open("rb") as fb:
                fb.seek(0, 2)
                if fb.tell():
                    fb.seek(-1, 2)
                    needs_newline = fb.read(1) != b"\n"
        self._fh = self.path.open("a", encoding="utf-8")
        if needs_newline:
            self._fh.write("\n")
        return self

    def __exit__(self, *exc) -> None:
        if self._fh:
            self._fh.close()

    def write(self, doc: Document) -> bool:
        """Vrai si le document est nouveau, faux s'il existait déjà."""
        if doc.doc_id in self._ids:
            return False
        self._fh.write(doc.model_dump_json() + "\n")
        self._fh.flush()  # un arrêt brutal ne perd que la ligne en cours
        self._ids.add(doc.doc_id)
        return True

    @property
    def known_ids(self) -> int:
        return len(self._ids)


class Checkpoint:
    """Cibles terminées : une relance saute ce qui est déjà fait (économise le quota)."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._done: set[str] = set()
        if self.path.exists():
            try:
                self._done = set(json.loads(self.path.read_text(encoding="utf-8")).get("done", []))
            except ValueError:
                self._done = set()

    def is_done(self, key: str) -> bool:
        return key in self._done

    def mark_done(self, key: str) -> None:
        self._done.add(key)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps({"done": sorted(self._done)}, indent=2), encoding="utf-8")
