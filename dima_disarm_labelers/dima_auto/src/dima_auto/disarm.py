from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone

from dima_auto.models import Post


def load_cited() -> dict[str, str]:
    from dima_auto.catalog import project_root

    path = project_root() / "vendor" / "disarm" / "techniques_cited.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    return {item["id"]: item["name"] for item in payload["techniques"]}


def disarm_from_posts(posts: list[Post]) -> dict:
    """Indices métadonnées seulement. Un texte seul ne prouve pas une technique DISARM."""
    names = load_cited()
    signals = []
    groups: dict[str, list[Post]] = {}
    for post in posts:
        key = re.sub(r"\s+", " ", post.text.casefold()).strip()
        if len(key) < 40:
            continue
        groups.setdefault(key, []).append(post)
    for copies in groups.values():
        authors = {post.author for post in copies if post.author}
        if len(copies) < 3 or len(authors) < 3:
            continue
        if not _tight_window(copies):
            continue
        signals.append(
            {
                "id": "T0049",
                "name": names["T0049"],
                "confidence": 0.35,
                "evidence": (
                    f"{len(copies)} messages identiques par {len(authors)} auteurs, "
                    "dans une fenêtre courte."
                ),
                "post_ids": [post.id for post in copies],
                "limit": (
                    "Indice faible de répétition. Ce n'est pas une preuve d'inondation, "
                    f"ni de bots ({names['T0049.003']})."
                ),
            }
        )
    return {
        "license": "CC-BY-4.0",
        "source": "https://github.com/VIGINUM-FR/DISARM-FR",
        "signals": signals,
        "not_observable_from_text": [
            {
                "id": "T0090",
                "name": names["T0090"],
                "why": "Un pseudo ne permet pas de conclure qu'un compte est inauthentique.",
            },
            {
                "id": "T0090.004",
                "name": names["T0090.004"],
                "why": "Un compte marionnette se voit sur le graphe de comptes, pas sur une phrase.",
            },
            {
                "id": "T0092",
                "name": names["T0092"],
                "why": "La construction d'un réseau demande des liens entre comptes, absents d'une page.",
            },
            {
                "id": "T0129.005",
                "name": names["T0129.005"],
                "why": "La coordination sur un canal chiffré n'apparaît pas dans le fil public.",
            },
        ],
    }


def _tight_window(posts: list[Post], seconds: int = 120) -> bool:
    stamps = []
    for post in posts:
        if not post.timestamp:
            return False
        try:
            stamps.append(datetime.fromisoformat(post.timestamp.replace("Z", "+00:00")))
        except ValueError:
            return False
    if not stamps:
        return False
    stamps = [stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc) for stamp in stamps]
    return max(stamps) - min(stamps) <= timedelta(seconds=seconds)

