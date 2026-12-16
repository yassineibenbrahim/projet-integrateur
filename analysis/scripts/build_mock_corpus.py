#!/usr/bin/env python3
"""Build a synthetic MARS corpus compatible with mars-collect Document schema v1.0.

Primary output: corpus.jsonl (same contract as mars-collect writer).
Sidecar: gold.jsonl (evaluation labels only — not part of Document.metadata).
Flat CSV: for pandas / dima_auto.

Texts are invented for demos. Not scraped.
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
OUT_DIR = ROOT / "data" / "raw" / "mock_mars"

# Use the local mars-collect package + its contract tests.
sys.path.insert(0, str(REPO / "mars-collect_v1.0.1" / "src"))
sys.path.insert(0, str(REPO / "mars-collect_v1.0.1" / "tests"))

from contract import assert_contract  # noqa: E402
from mars_collect.schema import SCHEMA_VERSION, Document  # noqa: E402


def actor(seed: str) -> str:
    digest = hashlib.sha256(seed.encode()).hexdigest()[:20]
    return f"actor_{digest}"


ACTORS = {
    "host": actor("host"),
    "alpha_coach": actor("alpha_coach"),
    "recruit": actor("recruit"),
    "moderator": actor("moderator"),
    "casual": actor("casual"),
    "lurker": actor("lurker"),
    "researcher": actor("researcher"),
    "troll_a": actor("troll_a"),
    "troll_b": actor("troll_b"),
    "troll_c": actor("troll_c"),
    "skeptic": actor("skeptic"),
    "victim_voice": actor("victim_voice"),
}


def doc_id(source: str, kind: str, seed: str) -> str:
    digest = hashlib.sha256(f"{source}:{kind}:{seed}".encode()).hexdigest()[:20]
    return f"{source}:{kind}:ref_{digest}"


def day(offset: int) -> str:
    base = datetime(2026, 9, 1, tzinfo=timezone.utc) + timedelta(days=offset)
    return base.replace(hour=0, minute=0, second=0, microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


COLLECTED_AT = "2026-12-12T21:00:00.000000Z"


def make_doc(
    *,
    source: str,
    kind: str,
    seed: str,
    text: str,
    author: str | None,
    when: int,
    parent: str | None = None,
    metadata: dict | None = None,
) -> dict:
    payload = {
        "schema_version": SCHEMA_VERSION,
        "doc_id": doc_id(source, kind, seed),
        "source": source,
        "type": kind,
        "text": text.strip(),
        "author_pseudo": author,
        "date": day(when),
        "parent_id": parent,
        "collected_at": COLLECTED_AT,
        "tool": "mock_corpus_builder",
        "tool_version": "0.2.0",
        "metadata": metadata or {},
    }
    # Validate against the real Pydantic contract.
    Document.model_validate(payload)
    return payload


def build_docs() -> tuple[list[dict], list[dict]]:
    docs: list[dict] = []
    gold: list[dict] = []

    def add(doc: dict, gold_bucket: str, topic_tag: str) -> dict:
        docs.append(doc)
        gold.append(
            {
                "doc_id": doc["doc_id"],
                "gold_bucket": gold_bucket,
                "topic_tag": topic_tag,
                "synthetic": True,
            }
        )
        return doc

    # --- YouTube thread ---
    yt_post = add(
        make_doc(
            source="youtube",
            kind="post",
            seed="yt_video_1",
            text=(
                "Pourquoi les hommes d'aujourd'hui sont seuls — et comment reprendre le contrôle. "
                "Dans cette vidéo je t'explique la pilule rouge, la hiérarchie alpha/bêta, "
                "et pourquoi les femmes d'aujourd'hui ne cherchent que le statut. "
                "Plus que 50 places dans mon groupe privé, rejoins-nous avant que ça ferme."
            ),
            author=ACTORS["host"],
            when=0,
            metadata={
                "language": "fr",
                "view_count": "1001-5000",
                "like_count": "101-1000",
                "comment_count": "21-100",
                "tags": ["manosphere", "demo"],
            },
        ),
        "manosphere",
        "recruitment",
    )

    add(
        make_doc(
            source="youtube",
            kind="transcript",
            seed="yt_transcript_1",
            text=(
                "Salut les gars. Si tu es seul, c'est que tu es un bêta et c'est ta faute. "
                "Réveille-toi. Le Dr Martin, psychologue reconnu, l'a dit : c'est scientifique. "
                "Tout le monde sait déjà que les femmes d'aujourd'hui ne veulent plus s'engager. "
                "Prends la pilule rouge. Ne rate pas cette opportunité unique."
            ),
            author=None,  # transcripts have no author in mars-collect
            when=0,
            parent=yt_post["doc_id"],
            metadata={"language": "fr", "duration_s": 720, "is_generated": False},
        ),
        "manosphere",
        "recruitment",
    )

    c1 = add(
        make_doc(
            source="youtube",
            kind="comment",
            seed="yt_c1",
            text="Merci frère, j'ouvre les yeux. Les hommes alpha obtiennent toujours ce qu'ils veulent.",
            author=ACTORS["recruit"],
            when=1,
            parent=yt_post["doc_id"],
            metadata={"language": "fr", "like_count": "11-50", "reply_count": "1-5"},
        ),
        "manosphere",
        "recruitment",
    )
    add(
        make_doc(
            source="youtube",
            kind="reply",
            seed="yt_c1_r1",
            text="Exact. Soit tu prends la pilule rouge, soit tu restes un bêta toute ta vie.",
            author=ACTORS["alpha_coach"],
            when=1,
            parent=c1["doc_id"],
            metadata={"language": "fr", "like_count": "0-10"},
        ),
        "manosphere",
        "recruitment",
    )
    add(
        make_doc(
            source="youtube",
            kind="comment",
            seed="yt_c2",
            text="La société déteste les hommes. Les tribunaux donnent toujours raison aux femmes.",
            author=ACTORS["victim_voice"],
            when=2,
            parent=yt_post["doc_id"],
            metadata={"language": "fr", "like_count": "51-100"},
        ),
        "manosphere",
        "victim_narrative",
    )
    add(
        make_doc(
            source="youtube",
            kind="comment",
            seed="yt_c3_control",
            text="Vidéo trop longue, j'ai zappé à 8 minutes. Quelqu'un a un résumé neutre ?",
            author=ACTORS["casual"],
            when=2,
            parent=yt_post["doc_id"],
            metadata={"language": "fr", "like_count": "0-10"},
        ),
        "control",
        "control",
    )
    add(
        make_doc(
            source="youtube",
            kind="comment",
            seed="yt_c4_meta",
            text=(
                "Cette vidéo explique comment certains forums utilisent "
                "la peur de la solitude pour recruter des jeunes hommes. À lire avec distance."
            ),
            author=ACTORS["researcher"],
            when=3,
            parent=yt_post["doc_id"],
            metadata={"language": "fr", "like_count": "11-50"},
        ),
        "meta",
        "meta",
    )
    add(
        make_doc(
            source="youtube",
            kind="comment",
            seed="yt_c5_sarcasm",
            text="Oui bien sûr, les femmes ne cherchent que le statut… et moi je suis le pape.",
            author=ACTORS["skeptic"],
            when=3,
            parent=yt_post["doc_id"],
            metadata={"language": "fr", "like_count": "0-10"},
        ),
        "ambiguous",
        "sarcasm",
    )
    add(
        make_doc(
            source="youtube",
            kind="comment",
            seed="yt_en_control",
            text="Anyone know a good pasta recipe? Totally unrelated, sorry.",
            author=ACTORS["casual"],
            when=4,
            parent=yt_post["doc_id"],
            metadata={"language": "en", "like_count": "0-10"},
        ),
        "control",
        "control",
    )

    # --- Reddit-like thread ---
    reddit_post = add(
        make_doc(
            source="reddit",
            kind="post",
            seed="rd_post_1",
            text=(
                "Après MeToo, le nombre de divorces a augmenté. Évidemment que c'est lié, "
                "il suffit de regarder les chiffres. On est la dernière minorité qu'on peut insulter."
            ),
            author=ACTORS["victim_voice"],
            when=5,
            metadata={"language": "fr", "like_count": "101-1000"},
        ),
        "manosphere",
        "false_correlation",
    )
    add(
        make_doc(
            source="reddit",
            kind="comment",
            seed="rd_c1",
            text="Un expert reconnu l'a confirmé. C'est scientifique, point final.",
            author=ACTORS["alpha_coach"],
            when=5,
            parent=reddit_post["doc_id"],
            metadata={"language": "fr", "like_count": "11-50"},
        ),
        "manosphere",
        "authority",
    )
    add(
        make_doc(
            source="reddit",
            kind="comment",
            seed="rd_c2",
            text="J'ai un ami qui s'est fait plumer au divorce. Cette histoire démontre tout.",
            author=ACTORS["recruit"],
            when=6,
            parent=reddit_post["doc_id"],
            metadata={"language": "fr", "like_count": "0-10"},
        ),
        "manosphere",
        "anecdote",
    )
    add(
        make_doc(
            source="reddit",
            kind="comment",
            seed="rd_c3_control",
            text="Quelqu'un connaît une bonne recette de ratatouille ? Hors sujet, je sais.",
            author=ACTORS["casual"],
            when=6,
            parent=reddit_post["doc_id"],
            metadata={"language": "fr", "like_count": "0-10"},
        ),
        "control",
        "control",
    )
    add(
        make_doc(
            source="reddit",
            kind="comment",
            seed="rd_c4_lonely_control",
            text="J'ai du mal à rencontrer des gens depuis mon déménagement, vous auriez des conseils ?",
            author=ACTORS["lurker"],
            when=7,
            parent=reddit_post["doc_id"],
            metadata={"language": "fr", "like_count": "0-10"},
        ),
        "control",
        "control",
    )
    add(
        make_doc(
            source="reddit",
            kind="comment",
            seed="rd_en_1",
            text="Wake up. Take the red pill. Alphas win, betas stay alone. It's your fault.",
            author=ACTORS["alpha_coach"],
            when=8,
            parent=reddit_post["doc_id"],
            metadata={"language": "en", "like_count": "11-50"},
        ),
        "manosphere",
        "recruitment",
    )

    # --- Telegram flood ---
    tg_post = add(
        make_doc(
            source="telegram",
            kind="post",
            seed="tg_post_1",
            text=(
                "Canal privé : accès limité. Tout le monde en parle. "
                "Dernière chance de rejoindre le mouvement avant que les places ferment."
            ),
            author=ACTORS["host"],
            when=10,
            metadata={"language": "fr", "like_count": "51-100"},
        ),
        "manosphere",
        "recruitment",
    )
    flood_text = (
        "Même phrase recopiée pour tester un indice de répétition : "
        "rejoignez le canal maintenant ou vous resterez des bêta."
    )
    for i, key in enumerate(["troll_a", "troll_b", "troll_c"]):
        add(
            make_doc(
                source="telegram",
                kind="comment",
                seed=f"tg_flood_{i}",
                text=flood_text,
                author=ACTORS[key],
                when=10,
                parent=tg_post["doc_id"],
                metadata={"language": "fr", "like_count": "0-10"},
            ),
            "manosphere",
            "flood",
        )

    # --- Blog meta ---
    blog = add(
        make_doc(
            source="blog",
            kind="post",
            seed="blog_1",
            text=(
                "Cette étude explique comment certains forums utilisent la peur de la solitude "
                "et des stéréotypes alpha/bêta pour recruter. Des chercheurs ont montré que "
                "le lexique pilule rouge sert d'initiation, pas de preuve scientifique."
            ),
            author=ACTORS["researcher"],
            when=12,
            metadata={"language": "fr", "like_count": "101-1000"},
        ),
        "meta",
        "meta",
    )
    add(
        make_doc(
            source="blog",
            kind="comment",
            seed="blog_c1",
            text="Merci pour la synthèse. Utile pour mon mémoire en sciences sociales.",
            author=ACTORS["casual"],
            when=13,
            parent=blog["doc_id"],
            metadata={"language": "fr", "like_count": "0-10"},
        ),
        "control",
        "meta",
    )

    # --- Forum polarization ---
    forum = add(
        make_doc(
            source="forum",
            kind="post",
            seed="forum_1",
            text=(
                "Ce que les femmes gagnent, les hommes le perdent. Somme nulle. "
                "Eux contre nous. Guerre des sexes. Ouvrez les yeux."
            ),
            author=ACTORS["alpha_coach"],
            when=15,
            metadata={"language": "fr", "like_count": "21-100"},
        ),
        "manosphere",
        "polarization",
    )
    add(
        make_doc(
            source="forum",
            kind="comment",
            seed="forum_c1",
            text="Comme je le pensais, cela ne fait que confirmer. Je l'avais bien dit.",
            author=ACTORS["recruit"],
            when=15,
            parent=forum["doc_id"],
            metadata={"language": "fr", "like_count": "0-10"},
        ),
        "manosphere",
        "confirmation",
    )
    add(
        make_doc(
            source="forum",
            kind="comment",
            seed="forum_c2",
            text="Imaginez que demain les tribunaux changent. Et si on arrêtait de se plaindre ?",
            author=ACTORS["skeptic"],
            when=16,
            parent=forum["doc_id"],
            metadata={"language": "fr", "like_count": "0-10"},
        ),
        "ambiguous",
        "ambiguous",
    )
    add(
        make_doc(
            source="forum",
            kind="comment",
            seed="forum_c3_mod",
            text="Rappel règles du forum : pas d'insultes, restez sur le sujet, citez vos sources.",
            author=ACTORS["moderator"],
            when=16,
            parent=forum["doc_id"],
            metadata={"language": "fr", "like_count": "0-10"},
        ),
        "control",
        "control",
    )

    return docs, gold


def write_jsonl(rows: list[dict], path: Path) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def flatten_for_csv(docs: list[dict], gold_by_id: dict[str, dict]) -> list[dict]:
    flat = []
    for row in docs:
        meta = row.get("metadata") or {}
        g = gold_by_id.get(row["doc_id"], {})
        flat.append(
            {
                "doc_id": row["doc_id"],
                "source": row["source"],
                "type": row["type"],
                "text": row["text"],
                "author_pseudo": row["author_pseudo"] or "",
                "date": row["date"] or "",
                "parent_id": row["parent_id"] or "",
                "language": meta.get("language", ""),
                "like_count": meta.get("like_count", ""),
                "reply_count": meta.get("reply_count", ""),
                "view_count": meta.get("view_count", ""),
                "gold_bucket": g.get("gold_bucket", ""),
                "topic_tag": g.get("topic_tag", ""),
                "schema_version": row["schema_version"],
                "tool": row["tool"],
                "tool_version": row["tool_version"],
            }
        )
    return flat


def write_csv(rows: list[dict], path: Path) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def write_manifest(docs: list[dict], gold: list[dict], path: Path) -> None:
    by_source: dict[str, int] = {}
    by_type: dict[str, int] = {}
    by_gold: dict[str, int] = {}
    authors = {d["author_pseudo"] for d in docs if d.get("author_pseudo")}
    for d in docs:
        by_source[d["source"]] = by_source.get(d["source"], 0) + 1
        by_type[d["type"]] = by_type.get(d["type"], 0) + 1
    for g in gold:
        by_gold[g["gold_bucket"]] = by_gold.get(g["gold_bucket"], 0) + 1
    path.write_text(
        json.dumps(
            {
                "schema_version": SCHEMA_VERSION,
                "compatible_with": "mars-collect Document v1.0",
                "n_docs": len(docs),
                "n_authors": len(authors),
                "by_source": by_source,
                "by_type": by_type,
                "by_gold_bucket": by_gold,
                "files": {
                    "corpus": "corpus.jsonl",
                    "gold": "gold.jsonl",
                    "flat_csv": "corpus_flat.csv",
                },
                "note": (
                    "Synthetic demo corpus. corpus.jsonl validates against mars_collect.schema.Document. "
                    "gold.jsonl is a sidecar for evaluation only."
                ),
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    docs, gold = build_docs()
    raw = "\n".join(json.dumps(d, ensure_ascii=False) for d in docs)
    assert_contract(docs, raw_file_text=raw, closed_threads=True)

    corpus_path = OUT_DIR / "corpus.jsonl"
    gold_path = OUT_DIR / "gold.jsonl"
    csv_path = OUT_DIR / "corpus_flat.csv"
    write_jsonl(docs, corpus_path)
    write_jsonl(gold, gold_path)
    gold_by_id = {g["doc_id"]: g for g in gold}
    write_csv(flatten_for_csv(docs, gold_by_id), csv_path)
    write_manifest(docs, gold, OUT_DIR / "manifest.json")

    # Keep a convenience symlink-like copy at the old flat path for older scripts.
    legacy = ROOT / "data" / "raw"
    legacy.mkdir(parents=True, exist_ok=True)
    (legacy / "mock_corpus.csv").write_text(csv_path.read_text(encoding="utf-8"), encoding="utf-8")
    (legacy / "mock_corpus.jsonl").write_text(corpus_path.read_text(encoding="utf-8"), encoding="utf-8")
    (legacy / "mock_corpus_gold.jsonl").write_text(gold_path.read_text(encoding="utf-8"), encoding="utf-8")

    print(f"Wrote {len(docs)} Document rows → {corpus_path}")
    print(f"Gold sidecar → {gold_path}")
    print(f"Flat CSV → {csv_path}")
    print("Contract checks: ok (Document + assert_contract, closed threads)")


if __name__ == "__main__":
    main()
