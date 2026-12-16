from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

from dima_auto.models import Hit, Post, Technique


def navigator_report(
    posts: list[Post],
    hits_by_post: list[list[Hit]],
    catalog: dict[str, Technique],
    *,
    title: str,
    date: str,
    notes: str,
) -> dict[str, Any]:
    grouped: dict[str, list[str]] = defaultdict(list)
    for post, hits in zip(posts, hits_by_post):
        for hit in hits:
            cues = ", ".join(hit.cues)
            grouped[hit.id].append(
                f"Message {post.id} (confiance {hit.confidence:.2f}) : « {hit.evidence} » "
                f"[indices : {cues}]"
            )
    techniques = []
    for tech_id in sorted(grouped):
        technique = catalog[tech_id]
        techniques.append(
            {
                "id": technique.id,
                "name": technique.name,
                "phase": technique.phase,
                "tactic_id": technique.tactic_id,
                "tactic_name": technique.tactic_name,
                "description": technique.description,
                "sections": technique.sections,
                "observation": "\n".join(grouped[tech_id]),
            }
        )
    return {
        "title": title,
        "date": date,
        "notes": notes,
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "techniques": techniques,
    }


def markdown_summary(
    posts: list[Post],
    hits_by_post: list[list[Hit]],
    extra_by_post: list[list[Hit]],
    notes_by_post: list[str | None],
    *,
    title: str,
) -> str:
    phase_counts: dict[str, int] = defaultdict(int)
    tech_counts: dict[str, int] = defaultdict(int)
    tech_names: dict[str, str] = {}
    extra_counts: dict[str, int] = defaultdict(int)
    for hits in hits_by_post:
        for hit in hits:
            phase_counts[hit.phase] += 1
            tech_counts[hit.id] += 1
            tech_names[hit.id] = hit.name
    for hits in extra_by_post:
        for hit in hits:
            extra_counts[hit.id] += 1
            tech_names[hit.id] = hit.name

    lines = [
        f"# {title}",
        "",
        "Détection automatique à relire. Chaque ligne cite le passage qui a déclenché la règle. "
        "Une technique DIMA décrit un procédé de manipulation, pas une idéologie.",
        "",
        "## Comptes par phase DIMA",
        "",
    ]
    if phase_counts:
        for phase in ("DETECT", "INFORM", "MEMORISE", "ACT"):
            if phase in phase_counts:
                lines.append(f"- {phase} : {phase_counts[phase]}")
    else:
        lines.append("- aucune")
    lines.extend(["", "## Comptes par technique DIMA", ""])
    if tech_counts:
        for tech_id, count in sorted(tech_counts.items(), key=lambda item: (-item[1], item[0])):
            lines.append(f"- {tech_id} {tech_names[tech_id]} : {count}")
    else:
        lines.append("- aucune")
    lines.extend(["", "## Étiquettes hors DIMA", ""])
    if extra_counts:
        for label_id, count in sorted(extra_counts.items(), key=lambda item: (-item[1], item[0])):
            lines.append(f"- {label_id} {tech_names[label_id]} : {count}")
    else:
        lines.append("- aucune")
    lines.extend(["", "## Messages", ""])
    for post, hits, extras, note in zip(posts, hits_by_post, extra_by_post, notes_by_post):
        lines.append(f"### {post.id}")
        lines.append("")
        lines.append(post.text)
        lines.append("")
        if note:
            lines.append(note)
            lines.append("")
        if not hits and not extras and not note:
            lines.append("Aucune technique retenue.")
            lines.append("")
        for hit in hits:
            cues = ", ".join(hit.cues)
            lines.append(
                f"- DIMA {hit.id} {hit.name} ({hit.phase}, confiance {hit.confidence:.2f}) : "
                f"« {hit.evidence} » (indices : {cues})"
            )
        for hit in extras:
            cues = ", ".join(hit.cues)
            lines.append(
                f"- hors DIMA {hit.id} {hit.name} (confiance {hit.confidence:.2f}) : "
                f"« {hit.evidence} » (indices : {cues})"
            )
        if hits or extras:
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"
