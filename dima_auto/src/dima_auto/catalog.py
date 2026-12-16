from __future__ import annotations

import json
from pathlib import Path

from dima_auto.models import Technique

PHASE_FILES = ("DETECT.json", "INFORM.json", "MEMORISE.json", "ACT.json")
DIMA_COMMIT = "4e07551789553334a6c65f82daef56334efd9fbe"


def project_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        data = parent / "vendor" / "dima" / "data"
        config = parent / "config" / "selection.yaml"
        if data.is_dir() and config.is_file():
            return parent
    raise FileNotFoundError(
        "Racine du projet introuvable (vendor/dima/data et config/selection.yaml)."
    )


def load_catalog(root: Path | None = None) -> dict[str, Technique]:
    root = root or project_root()
    data_dir = root / "vendor" / "dima" / "data"
    catalog: dict[str, Technique] = {}
    for filename in PHASE_FILES:
        payload = json.loads((data_dir / filename).read_text(encoding="utf-8"))
        phase = payload["phase"]
        for tactic in payload["tactics"]:
            for tech in tactic["techniques"]:
                item = Technique(
                    id=tech["id"],
                    name=tech["name"],
                    description=(tech.get("description") or "").strip(),
                    phase=phase,
                    tactic_id=tactic["id"],
                    tactic_name=tactic["name"],
                    sections=list(tech.get("sections") or []),
                )
                if item.id in catalog:
                    raise ValueError(f"Identifiant DIMA dupliqué : {item.id}")
                catalog[item.id] = item
    return catalog


def require_technique(catalog: dict[str, Technique], tech_id: str) -> Technique:
    if tech_id not in catalog:
        known = ", ".join(sorted(catalog))
        raise SystemExit(
            f"Identifiant inconnu dans la matrice DIMA : {tech_id}. "
            f"Codes présents dans le snapshot : {known}"
        )
    return catalog[tech_id]
