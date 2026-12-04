from __future__ import annotations

from pathlib import Path
from typing import Any

from dima_auto.catalog import load_catalog, project_root, require_technique
from dima_auto.disarm import disarm_from_posts
from dima_auto.extract import load_posts
from dima_auto.keywords import KeywordDetector, selection_ids
from dima_auto.llm import LLMDetector
from dima_auto.models import Hit, Post
from dima_auto.report import markdown_summary, navigator_report

DISCLAIMER = (
    "Détection automatique, à relire par un humain. "
    "Chaque technique retenue cite un passage et une confiance. "
    "DIMA décrit des procédés (rareté, autorité, suggestion…), pas des idéologies. "
    "Matrice : M82 Project, Apache-2.0, commit 4e07551789553334a6c65f82daef56334efd9fbe. "
    "Les étiquettes hors DIMA ne font pas partie du rapport Navigator."
)


def build_detector(name: str, root: Path):
    if name == "keywords":
        return KeywordDetector(root)
    if name == "llm":
        return LLMDetector()
    raise SystemExit("Détecteur inconnu. Choisir keywords ou llm.")


def analyze(
    source: str,
    *,
    detector_name: str = "keywords",
    selection_path: Path | None = None,
    title: str = "Analyse automatique DIMA",
    date: str = "",
    context: str = "",
    respect_robots: bool = True,
    root: Path | None = None,
) -> dict[str, Any]:
    root = root or project_root()
    catalog = load_catalog(root)
    selected_rows = selection_ids(root, selection_path)
    selected = []
    for tech_id, _why in selected_rows:
        require_technique(catalog, tech_id)
        selected.append(tech_id)
    detector = build_detector(detector_name, root)
    posts = load_posts(source, respect_robots=respect_robots)
    return analyze_posts(
        posts,
        catalog=catalog,
        selected=selected,
        detector=detector,
        title=title,
        date=date,
        context=context,
        source=source,
    )


def analyze_posts(
    posts: list[Post],
    *,
    catalog,
    selected: list[str],
    detector,
    title: str,
    date: str,
    context: str,
    source: str,
) -> dict[str, Any]:
    covered = set(getattr(detector, "rules", {}) or {})
    missing_rules = [tech_id for tech_id in selected if covered and tech_id not in covered]
    dima_by_post: list[list[Hit]] = []
    extra_by_post: list[list[Hit]] = []
    notes: list[str | None] = []
    post_rows = []
    for post in posts:
        dima_hits, extra_hits, note = detector.detect(post, catalog, selected)
        for hit in dima_hits + extra_hits:
            if hit.evidence not in post.text:
                raise RuntimeError(f"Citation absente du message {post.id} : {hit.evidence}")
        dima_by_post.append(dima_hits)
        extra_by_post.append(extra_hits)
        notes.append(note)
        post_rows.append(
            {
                "id": post.id,
                "author": post.author,
                "timestamp": post.timestamp,
                "text": post.text,
                "review_note": note,
                "techniques": [hit.as_dict() for hit in dima_hits],
                "extra_labels": [hit.as_dict() for hit in extra_hits],
            }
        )
    notes_text = " ".join(
        part
        for part in (
            context,
            DISCLAIMER,
        )
        if part
    )
    navigator = navigator_report(
        posts,
        dima_by_post,
        catalog,
        title=title,
        date=date,
        notes=notes_text,
    )
    summary = markdown_summary(
        posts,
        dima_by_post,
        extra_by_post,
        notes,
        title=title,
    )
    return {
        "tool": "dima_auto",
        "version": "0.1.0",
        "detector": detector.name,
        "input": source,
        "disclaimer": DISCLAIMER,
        "selection": selected,
        "selected_without_rules": missing_rules,
        "posts": post_rows,
        "navigator_report": navigator,
        "disarm": disarm_from_posts(posts),
        "summary_markdown": summary,
    }
