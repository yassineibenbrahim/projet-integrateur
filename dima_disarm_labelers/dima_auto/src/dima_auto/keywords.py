from __future__ import annotations

import re
from pathlib import Path

import yaml

from dima_auto.catalog import project_root, require_technique
from dima_auto.models import Hit, Post, Technique


def load_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def selection_ids(root: Path | None = None, path: Path | None = None) -> list[tuple[str, str]]:
    root = root or project_root()
    payload = load_yaml(path or (root / "config" / "selection.yaml"))
    rows = []
    for item in payload.get("techniques") or []:
        tech_id = str(item["id"]).strip()
        why = str(item.get("why") or "").strip()
        rows.append((tech_id, why))
    if not rows:
        raise SystemExit("La sélection est vide.")
    return rows


def combine_confidence(weights: list[float]) -> float:
    if not weights:
        return 0.0
    product = 1.0
    for weight in weights:
        product *= 1.0 - max(0.0, min(0.95, weight))
    # Une règle lexicale ne dépasse pas 0,90 : ce n'est pas une certitude.
    return round(min(0.9, 1.0 - product), 3)


def _sentence_around(text: str, start: int, end: int) -> str:
    left = max(text.rfind(".", 0, start), text.rfind("!", 0, start), text.rfind("?", 0, start))
    right_candidates = [text.find(mark, end) for mark in ".!?"]
    right_candidates = [pos for pos in right_candidates if pos != -1]
    right = min(right_candidates) + 1 if right_candidates else len(text)
    snippet = text[left + 1 : right].strip()
    return snippet or text[start:end]


class KeywordDetector:
    name = "keywords"

    def __init__(self, root: Path | None = None, rules_path: Path | None = None, extra_path: Path | None = None):
        self.root = root or project_root()
        rules_doc = load_yaml(rules_path or (self.root / "config" / "rules.yaml"))
        extra_doc = load_yaml(extra_path or (self.root / "config" / "extra_labels.yaml"))
        self.min_confidence = float(rules_doc.get("min_confidence") or 0.65)
        self.meta_patterns = [
            re.compile(pattern, re.IGNORECASE)
            for pattern in (rules_doc.get("meta_discourse") or [])
        ]
        self.rules = rules_doc.get("rules") or {}
        self.extra_labels = extra_doc.get("labels") or []

    def meta_reason(self, text: str) -> str | None:
        for pattern in self.meta_patterns:
            match = pattern.search(text)
            if match:
                return match.group(0)
        return None

    def detect(
        self,
        post: Post,
        catalog: dict[str, Technique],
        selected: list[str],
    ) -> tuple[list[Hit], list[Hit], str | None]:
        reason = self.meta_reason(post.text)
        if reason:
            return [], [], (
                "Message écarté : il commente le phénomène "
                f"(« {reason} ») au lieu de l'employer. Heuristique, à vérifier."
            )
        dima_hits = []
        for tech_id in selected:
            technique = require_technique(catalog, tech_id)
            rule = self.rules.get(tech_id)
            if not rule:
                continue
            hit = self._match_rule(post.text, technique, rule, kind="dima")
            if hit:
                dima_hits.append(hit)
        extra_hits = []
        for label in self.extra_labels:
            fake = Technique(
                id=label["id"],
                name=label["name"],
                description=label.get("why") or "",
                phase="HORS_DIMA",
                tactic_id="",
                tactic_name="",
            )
            hit = self._match_rule(post.text, fake, label, kind="extra")
            if hit:
                extra_hits.append(hit)
        return dima_hits, extra_hits, None

    def _match_rule(self, text: str, technique: Technique, rule: dict, *, kind: str) -> Hit | None:
        threshold = float(rule.get("min_confidence") or self.min_confidence)
        matches = []
        for spec in rule.get("patterns") or []:
            pattern = re.compile(spec["regex"], re.IGNORECASE)
            found = pattern.search(text)
            if not found:
                continue
            matches.append((float(spec.get("weight") or 0.7), found))
        if not matches:
            return None
        confidence = combine_confidence([weight for weight, _ in matches])
        if confidence < threshold:
            return None
        weight, best = max(matches, key=lambda item: (item[0], len(item[1].group(0))))
        del weight
        evidence = _sentence_around(text, best.start(), best.end())
        if evidence not in text and best.group(0) not in text:
            return None
        return Hit(
            id=technique.id,
            name=technique.name,
            phase=technique.phase,
            tactic_id=technique.tactic_id,
            tactic_name=technique.tactic_name,
            evidence=evidence,
            start=best.start(),
            end=best.end(),
            confidence=confidence,
            cues=[match.group(0) for _, match in matches],
            kind=kind,
        )
