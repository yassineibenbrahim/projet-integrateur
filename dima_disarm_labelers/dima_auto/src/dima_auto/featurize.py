"""Ajoute des colonnes DIMA, hors DIMA et DISARM à un CSV ou un JSON."""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

from dima_auto.catalog import load_catalog, project_root, require_technique
from dima_auto.keywords import KeywordDetector, load_yaml, selection_ids
from dima_auto.models import Post, Technique

TEXT_CANDIDATES = ("text", "texte", "content", "body", "message", "post", "comment")
AUTHOR_CANDIDATES = ("author", "username", "user", "auteur", "pseudo")
ID_CANDIDATES = ("id", "post_id", "review_id", "message_id")


def featurize(
    source: str,
    output: str,
    *,
    text_column: str | None = None,
    author_column: str | None = None,
    id_column: str | None = None,
    root: Path | None = None,
) -> dict:
    root = root or project_root()
    kind, rows = _read_table(source)
    if not rows:
        raise SystemExit("Le fichier ne contient aucune ligne.")
    text_key = text_column or _pick(rows, TEXT_CANDIDATES)
    if not text_key:
        raise SystemExit(
            "Colonne de texte introuvable. Passe --text-column. "
            f"Colonnes vues : {', '.join(_keys(rows))}"
        )
    author_key = author_column or _pick(rows, AUTHOR_CANDIDATES)
    id_key = id_column or _pick(rows, ID_CANDIDATES)

    catalog = load_catalog(root)
    selected = []
    for tech_id, _why in selection_ids(root):
        require_technique(catalog, tech_id)
        selected.append(tech_id)
    detector = KeywordDetector(root)
    disarm_rules = (load_yaml(root / "config" / "disarm_text.yaml").get("text") or [])
    extra_ids = [item["id"] for item in detector.extra_labels]
    disarm_ids = [item["id"] for item in disarm_rules]

    posts = []
    for index, row in enumerate(rows, start=1):
        raw_id = row.get(id_key) if id_key else None
        author = row.get(author_key) if author_key else None
        posts.append(
            Post(
                id=str(raw_id if raw_id not in (None, "") else index),
                text=str(row.get(text_key) or ""),
                author=str(author) if author not in (None, "") else None,
            )
        )
    duplicate_counts = _duplicate_counts(posts)
    author_counts = _author_counts(posts)

    enriched = []
    for row, post in zip(rows, posts):
        dima_hits, extra_hits, note = detector.detect(post, catalog, selected)
        if note:
            disarm_hits = []
        else:
            disarm_hits = _disarm_text(detector, post.text, disarm_rules)
        features = _feature_row(
            post,
            dima_hits,
            extra_hits,
            disarm_hits,
            selected,
            extra_ids,
            disarm_ids,
            note,
            duplicate_counts.get(_norm(post.text), 1),
            author_counts.get(post.author or "", 0),
        )
        enriched.append({**row, **features})

    feature_names = list(_empty_features(selected, extra_ids, disarm_ids))
    _write_table(output, enriched, kind, feature_names)
    flagged = sum(1 for row in enriched if row["dima_labels"])
    return {
        "rows": len(enriched),
        "flagged_dima": flagged,
        "text_column": text_key,
        "feature_columns": feature_names,
        "output": output,
    }


def _feature_row(
    post: Post,
    dima_hits,
    extra_hits,
    disarm_hits,
    selected: list[str],
    extra_ids: list[str],
    disarm_ids: list[str],
    note: str | None,
    duplicates: int,
    author_posts: int,
) -> dict:
    features = _empty_features(selected, extra_ids, disarm_ids)
    by_dima = {hit.id: hit for hit in dima_hits}
    by_extra = {hit.id: hit for hit in extra_hits}
    by_disarm = {hit.id: hit for hit in disarm_hits}
    for tech_id in selected:
        hit = by_dima.get(tech_id)
        if hit:
            features[f"dima_{tech_id}"] = hit.confidence
            features[f"dima_phase_{hit.phase}"] += 1
    for label_id in extra_ids:
        hit = by_extra.get(label_id)
        if hit:
            features[f"extra_{label_id}"] = hit.confidence
    for tech_id in disarm_ids:
        hit = by_disarm.get(tech_id)
        if hit:
            features[f"disarm_{tech_id}"] = hit.confidence
    features["dima_labels"] = "|".join(hit.id for hit in dima_hits)
    features["dima_evidence"] = _evidence(dima_hits)
    features["extra_labels"] = "|".join(hit.id for hit in extra_hits)
    features["extra_evidence"] = _evidence(extra_hits)
    features["disarm_labels"] = "|".join(hit.id for hit in disarm_hits)
    features["disarm_evidence"] = _evidence(disarm_hits)
    features["feat_text_duplicates"] = duplicates
    features["feat_author_posts"] = author_posts
    if duplicates >= 3 and len(_norm(post.text)) >= 40:
        features["disarm_T0049"] = 0.35
        flood = "T0049"
        features["disarm_labels"] = "|".join(
            part for part in (features["disarm_labels"], flood) if part
        )
        features["disarm_evidence"] = " | ".join(
            part
            for part in (
                features["disarm_evidence"],
                f"T0049: {duplicates} copies du même texte dans le fichier",
            )
            if part
        )
    features["review_note"] = note or ""
    return features


def _empty_features(selected: list[str], extra_ids: list[str], disarm_ids: list[str]) -> dict:
    features: dict = {}
    for tech_id in selected:
        features[f"dima_{tech_id}"] = 0.0
    for phase in ("DETECT", "INFORM", "MEMORISE", "ACT"):
        features[f"dima_phase_{phase}"] = 0
    features["dima_labels"] = ""
    features["dima_evidence"] = ""
    for label_id in extra_ids:
        features[f"extra_{label_id}"] = 0.0
    features["extra_labels"] = ""
    features["extra_evidence"] = ""
    for tech_id in disarm_ids:
        features[f"disarm_{tech_id}"] = 0.0
    features["disarm_T0049"] = 0.0
    features["disarm_labels"] = ""
    features["disarm_evidence"] = ""
    features["feat_text_duplicates"] = 1
    features["feat_author_posts"] = 0
    features["review_note"] = ""
    return features


def _disarm_text(detector: KeywordDetector, text: str, rules: list[dict]):
    hits = []
    for rule in rules:
        technique = Technique(
            id=rule["id"],
            name=rule["name"],
            description="",
            phase="DISARM",
            tactic_id="",
            tactic_name="",
        )
        hit = detector._match_rule(text, technique, rule, kind="disarm")
        if hit:
            hits.append(hit)
    return hits


def _evidence(hits) -> str:
    return " | ".join(f"{hit.id}: {hit.evidence}" for hit in hits)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.casefold()).strip()


def _duplicate_counts(posts: list[Post]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for post in posts:
        key = _norm(post.text)
        if len(key) < 40:
            continue
        counts[key] = counts.get(key, 0) + 1
    return counts


def _author_counts(posts: list[Post]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for post in posts:
        if not post.author:
            continue
        counts[post.author] = counts.get(post.author, 0) + 1
    return counts


def _keys(rows: list[dict]) -> list[str]:
    keys: list[str] = []
    for row in rows:
        for key in row:
            if key not in keys:
                keys.append(key)
    return keys


def _pick(rows: list[dict], candidates: tuple[str, ...]) -> str | None:
    folded = {key.casefold(): key for key in _keys(rows)}
    for candidate in candidates:
        if candidate.casefold() in folded:
            return folded[candidate.casefold()]
    return None


def _read_table(source: str) -> tuple[str, list[dict]]:
    path = Path(source)
    if not path.is_file():
        raise SystemExit(f"Fichier introuvable : {source}")
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        return "csv", rows
    if suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("posts"), list):
            rows = data["posts"]
        elif isinstance(data, list):
            rows = data
        else:
            raise SystemExit("JSON attendu : une liste d'objets, ou {\"posts\": [...]}.")
        if rows and not isinstance(rows[0], dict):
            raise SystemExit("Chaque élément JSON doit être un objet avec un champ texte.")
        return "json", rows
    raise SystemExit("featurize accepte un .csv ou un .json.")


def _write_table(output: str, rows: list[dict], kind: str, feature_names: list[str]) -> None:
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    suffix = path.suffix.lower()
    out_kind = "csv" if suffix == ".csv" else "json" if suffix == ".json" else kind
    original = [key for key in _keys(rows) if key not in feature_names]
    if out_kind == "csv":
        fieldnames = original + feature_names
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
        return
    payload = [{key: row.get(key) for key in original + feature_names} for row in rows]
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
