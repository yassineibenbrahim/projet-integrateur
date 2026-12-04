"""Test de contrat : tout corpus produit par n'importe quel collecteur doit respecter ces règles."""
from __future__ import annotations

import re
from datetime import datetime

from mars_collect.schema import SCHEMA_VERSION, DocType

PII = [re.compile(p) for p in (r"[\w.+-]+@[\w-]+\.[\w.-]+", r"https?://", r"(?<![\w\[])@\w{2,}")]


def assert_contract(docs: list[dict], raw_file_text: str = "", forbidden: tuple[str, ...] = (), closed_threads: bool = False,
                    raw_ids: tuple[str, ...] = ()) -> None:
    ids = [d["doc_id"] for d in docs]
    assert len(ids) == len(set(ids)), "doc_id dupliqué"
    for d in docs:
        assert d["schema_version"] == SCHEMA_VERSION
        assert d["type"] in {t.value for t in DocType}
        assert d["text"].strip(), f"texte vide: {d['doc_id']}"
        assert d["author_pseudo"] is None or d["author_pseudo"].startswith("actor_")
        assert d["tool"] and d["tool_version"]
        datetime.fromisoformat(d["collected_at"])
        for rx in PII:
            assert not rx.search(d["text"]), f"PII restante dans {d['doc_id']}: {d['text']!r}"
            assert not rx.search(str(d["metadata"])), f"PII dans les métadonnées de {d['doc_id']}"
        assert d["doc_id"].split(":")[1] == d["type"]
        assert d["doc_id"].split(":")[2].startswith("ref_"), "identifiant externe non haché"
        assert "video_id" not in d["metadata"]
    if closed_threads:
        for d in docs:
            if d["parent_id"]:
                assert d["parent_id"] in set(ids), f"parent introuvable: {d['parent_id']}"
    for secret in forbidden:
        assert secret not in raw_file_text, f"donnée brute présente dans le corpus: {secret!r}"
    for raw in raw_ids:  # un identifiant externe brut ne doit apparaître nulle part
        assert f':{raw}"' not in raw_file_text and f'"{raw}"' not in raw_file_text, f"id brut: {raw}"
