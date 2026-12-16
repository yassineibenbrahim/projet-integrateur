from __future__ import annotations

from pathlib import Path

import pandas as pd

from mars_analysis.eda import basic_profile, thread_stats, top_terms


DASHBOARD_SPECS = [
    {
        "id": "corpus_overview",
        "title": "Corpus overview",
        "why": "How many documents, authors, platforms, and content types are in the dump.",
        "charts": ["bar_by_source", "bar_by_type", "timeline_posts_per_day"],
    },
    {
        "id": "author_activity",
        "title": "Author activity",
        "why": "A few active accounts vs many one-shot authors changes how communities look.",
        "charts": ["top_authors_bar", "author_gini"],
    },
    {
        "id": "length_and_duplicates",
        "title": "Length and duplicates",
        "why": "Short replies, long transcripts, exact copy-paste and semantic near-duplicates.",
        "charts": ["length_hist", "duplicate_share", "semantic_near_dups"],
    },
    {
        "id": "language_emoji",
        "title": "Language and emoji",
        "why": "Declared vs detected language, and emoji usage as a soft signal.",
        "charts": ["lang_declared_vs_detected", "emoji_freq"],
    },
    {
        "id": "lexical_signals",
        "title": "Lexical signals",
        "why": "Frequent content words and manosphere cues before any classifier.",
        "charts": ["top_terms_bar", "signal_hit_rate"],
    },
    {
        "id": "semantic_topics",
        "title": "Semantic topics / clusters",
        "why": "Multilingual embeddings + KMeans topics; prototype scores for techniques.",
        "charts": ["cluster_sizes", "cluster_terms", "sem_bucket_bars", "sem_top_labels"],
    },
    {
        "id": "dima_disarm_labels",
        "title": "DIMA / DISARM / extra labels",
        "why": "How often each technique fires, and which ones co-occur on the same message.",
        "charts": ["label_frequency", "phase_bars", "cooccurrence_heatmap", "keyword_vs_semantic"],
    },
    {
        "id": "gold_sanity",
        "title": "Gold-bucket sanity (demo only)",
        "why": "On the mock corpus, compare automatic labels with gold_bucket (manosphere / control / meta).",
        "charts": ["confusion_like_table", "sem_bucket_vs_gold"],
    },
    {
        "id": "thread_structure",
        "title": "Thread structure",
        "why": "Which root posts attract replies; reply depth distribution.",
        "charts": ["threads_by_children", "reply_depth_hist"],
    },
]


MANOSPHERE_CUES = [
    r"pilule rouge|red pill",
    r"\balpha\b",
    r"\bb[eê]ta\b|\bbeta\b",
    r"c['’]est ta faute",
    r"les femmes",
    r"derni[eè]re minorit[eé]",
    r"ouvrez? les yeux|r[eé]veille",
]


def cue_hits(df: pd.DataFrame) -> pd.DataFrame:
    work = df.copy()
    text = work["text"].fillna("").astype(str)
    for pattern in MANOSPHERE_CUES:
        name = pattern[:24].replace("\\", "").replace("|", "_")
        work[f"cue_{name}"] = text.str.contains(pattern, case=False, regex=True)
    cue_cols = [c for c in work.columns if c.startswith("cue_")]
    work["n_cues"] = work[cue_cols].sum(axis=1)
    work["has_cue"] = work["n_cues"] > 0
    return work


def label_columns(df: pd.DataFrame, prefix: str) -> list[str]:
    return [c for c in df.columns if c.startswith(prefix) and df[c].dtype != object]


def label_summary(df: pd.DataFrame) -> dict:
    out = {}
    for prefix, key in (
        ("dima_TE", "dima"),
        ("extra_", "extra"),
        ("disarm_T", "disarm"),
    ):
        cols = [c for c in df.columns if c.startswith(prefix)]
        # Keep numeric confidence columns only.
        numeric = []
        for col in cols:
            if col.endswith("_labels") or col.endswith("_evidence"):
                continue
            try:
                series = pd.to_numeric(df[col], errors="coerce").fillna(0)
            except Exception:
                continue
            numeric.append((col, float((series > 0).mean()), float(series.mean())))
        out[key] = [
            {"column": name, "hit_rate": hit, "mean_score": mean}
            for name, hit, mean in sorted(numeric, key=lambda x: -x[1])
        ]
    if "dima_labels" in df.columns:
        exploded = (
            df["dima_labels"]
            .fillna("")
            .astype(str)
            .str.split("|")
            .explode()
            .replace("", pd.NA)
            .dropna()
        )
        out["dima_label_counts"] = exploded.value_counts().to_dict()
    return out


def build_dashboard_tables(df: pd.DataFrame) -> dict[str, pd.DataFrame | dict | list]:
    profile = basic_profile(df)
    cues = cue_hits(df)
    return {
        "specs": DASHBOARD_SPECS,
        "profile": profile,
        "top_terms": top_terms(df),
        "threads": thread_stats(df),
        "cue_rate": float(cues["has_cue"].mean()) if len(cues) else 0.0,
        "cue_counts": {
            col: int(cues[col].sum()) for col in cues.columns if col.startswith("cue_")
        },
        "label_summary": label_summary(df) if any(c.startswith("dima_") for c in df.columns) else {},
    }


def write_markdown_report(tables: dict, path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    profile = tables["profile"]
    lines = [
        "# MARS analysis MVP — dashboard briefing",
        "",
        "This report lists the analyses worth showing to researchers on an imported corpus.",
        "Numbers below come from the current dataset pass.",
        "",
        "## Planned dashboards",
        "",
    ]
    for spec in tables["specs"]:
        lines.append(f"- **{spec['title']}** (`{spec['id']}`): {spec['why']}")
        lines.append(f"  Charts: {', '.join(spec['charts'])}")
    lines.extend(
        [
            "",
            "## Corpus snapshot",
            "",
            f"- Documents: {profile['n_docs']}",
            f"- Authors: {profile['n_authors']}",
            f"- Sources: {profile['by_source']}",
            f"- Types: {profile['by_type']}",
            f"- Languages: {profile['by_lang']}",
            f"- Gold buckets: {profile['by_gold_bucket']}",
            f"- Exact duplicate rows: {profile['exact_duplicate_rows']}",
            f"- Mean tokens: {profile['length']['tokens_mean']:.1f}",
            "",
            "## Top content terms",
            "",
        ]
    )
    for term, count in tables["top_terms"][:20]:
        lines.append(f"- {term}: {count}")
    lines.extend(["", "## Manosphere cue hit-rate", "", f"- Share of docs with ≥1 cue: {tables['cue_rate']:.2%}", ""])
    for cue, count in tables["cue_counts"].items():
        lines.append(f"- {cue}: {count}")
    if tables.get("label_summary"):
        lines.extend(["", "## Automatic labels (if featurized)", ""])
        for family, rows in tables["label_summary"].items():
            if family.endswith("_counts") and isinstance(rows, dict):
                lines.append(f"### {family}")
                for key, value in rows.items():
                    lines.append(f"- {key}: {value}")
                continue
            if not isinstance(rows, list):
                continue
            lines.append(f"### {family}")
            for row in rows[:12]:
                lines.append(
                    f"- {row['column']}: hit_rate={row['hit_rate']:.2%}, mean={row['mean_score']:.3f}"
                )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
