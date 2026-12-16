"""Corpus analytics: language, frequency, co-occurrence, threads, authors, time."""

from __future__ import annotations

import json
from collections import Counter
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

from mars_analysis.dashboards import cue_hits, label_summary
from mars_analysis.eda import basic_profile, thread_stats
from mars_analysis.embeddings import (
    DEFAULT_MODEL,
    cluster_documents,
    cluster_term_labels,
    embed_corpus,
    nearest_neighbors,
)
from mars_analysis.preprocess import emoji_frequencies, enrich_documents, term_frequencies
from mars_analysis.semantics import attach_semantic_scores, keyword_semantic_agreement


def _reply_depth(df: pd.DataFrame) -> pd.Series:
    """0 = root (no parent or parent missing), else hops to a root (capped)."""
    if "doc_id" not in df.columns or "parent_id" not in df.columns:
        return pd.Series([0] * len(df), index=df.index)
    id_to_parent = dict(zip(df["doc_id"].astype(str), df["parent_id"].fillna("").astype(str)))
    depths = {}

    def depth(doc_id: str, seen: set[str] | None = None) -> int:
        if doc_id in depths:
            return depths[doc_id]
        seen = seen or set()
        if doc_id in seen:
            return 0
        seen.add(doc_id)
        parent = id_to_parent.get(doc_id, "")
        if not parent or parent not in id_to_parent:
            depths[doc_id] = 0
            return 0
        depths[doc_id] = min(1 + depth(parent, seen), 20)
        return depths[doc_id]

    return df["doc_id"].astype(str).map(depth)


def author_concentration(df: pd.DataFrame) -> dict:
    if "author_pseudo" not in df.columns or df["author_pseudo"].dropna().empty:
        return {"n_authors": 0, "top1_share": 0.0, "top3_share": 0.0, "gini": 0.0}
    counts = df["author_pseudo"].dropna().value_counts()
    total = float(counts.sum())
    shares = (counts / total).to_numpy(dtype=float)
    # Gini
    if len(shares) == 0:
        gini = 0.0
    else:
        sorted_s = np.sort(shares)
        n = len(sorted_s)
        idx = np.arange(1, n + 1)
        gini = float((2 * np.sum(idx * sorted_s) / np.sum(sorted_s) - (n + 1)) / n)
    return {
        "n_authors": int(len(counts)),
        "top1_share": float(shares[0]) if len(shares) else 0.0,
        "top3_share": float(shares[:3].sum()) if len(shares) else 0.0,
        "gini": gini,
        "top_authors": counts.head(10).to_dict(),
    }


def label_cooccurrence(df: pd.DataFrame, *, min_pair_count: int = 1) -> pd.DataFrame:
    """Co-occurrence of DIMA + extra keyword labels on the same document."""
    pair_counts: Counter[tuple[str, str]] = Counter()
    unary: Counter[str] = Counter()
    for _, row in df.iterrows():
        labels: list[str] = []
        for col in ("dima_labels", "extra_labels", "disarm_labels"):
            raw = str(row.get(col) or "")
            if raw and raw != "nan":
                labels.extend(x for x in raw.split("|") if x)
        labels = sorted(set(labels))
        unary.update(labels)
        for a, b in combinations(labels, 2):
            pair_counts[(a, b)] += 1
    rows = []
    for (a, b), c in pair_counts.items():
        if c < min_pair_count:
            continue
        rows.append(
            {
                "label_a": a,
                "label_b": b,
                "count": c,
                "support_a": unary[a],
                "support_b": unary[b],
                "jaccard": c / max(unary[a] + unary[b] - c, 1),
            }
        )
    return pd.DataFrame(rows).sort_values("count", ascending=False) if rows else pd.DataFrame(
        columns=["label_a", "label_b", "count", "support_a", "support_b", "jaccard"]
    )


def temporal_profile(df: pd.DataFrame) -> pd.DataFrame:
    if "date" not in df.columns:
        return pd.DataFrame()
    work = df.copy()
    work["date_day"] = pd.to_datetime(work["date"], errors="coerce").dt.floor("D")
    work = work.dropna(subset=["date_day"])
    if work.empty:
        return pd.DataFrame()
    daily = work.groupby("date_day").size().rename("n_docs").reset_index()
    if "gold_bucket" in work.columns:
        buckets = (
            work.groupby(["date_day", "gold_bucket"]).size().unstack(fill_value=0).reset_index()
        )
        daily = daily.merge(buckets, on="date_day", how="left")
    return daily.sort_values("date_day")


def run_full_analytics(
    df: pd.DataFrame,
    *,
    output_dir: str | Path,
    model_name: str = DEFAULT_MODEL,
    skip_embeddings: bool = False,
    n_clusters: int | None = None,
) -> dict:
    """Run preprocess + keyword cues + embeddings/semantics + summary tables."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    work = enrich_documents(df)
    work = cue_hits(work)
    work["reply_depth"] = _reply_depth(work)
    work["is_root"] = work["reply_depth"] == 0

    profile = basic_profile(work)
    profile["author_concentration"] = author_concentration(work)
    profile["lang_detected"] = (
        work["lang_detected"].fillna("unknown").value_counts().to_dict()
    )
    profile["lang_mismatch_rate"] = float(work["lang_mismatch"].mean()) if len(work) else 0.0
    profile["emoji_docs_share"] = float((work["n_emojis"] > 0).mean()) if len(work) else 0.0
    profile["reply_depth"] = work["reply_depth"].value_counts().sort_index().to_dict()

    terms = term_frequencies(work, n=40)
    emojis = emoji_frequencies(work)
    threads = thread_stats(work)
    cooc = label_cooccurrence(work)
    temporal = temporal_profile(work)
    labels = label_summary(work) if any(c.startswith("dima_") for c in work.columns) else {}

    clusters = pd.DataFrame()
    cluster_labels = pd.DataFrame()
    neighbors = pd.DataFrame()
    agreement = pd.DataFrame()
    bundle = None

    if not skip_embeddings and len(work) > 0:
        cache = out / "embeddings.npz"
        bundle = embed_corpus(work, text_column="text_norm", model_name=model_name, cache_path=cache)
        clusters = cluster_documents(bundle, n_clusters=n_clusters)
        cluster_labels = cluster_term_labels(work, clusters)
        neighbors = nearest_neighbors(bundle, top_k=3, min_sim=0.50)
        work = work.merge(clusters, on="doc_id", how="left")
        work = work.merge(neighbors, on="doc_id", how="left")
        work = attach_semantic_scores(
            work,
            bundle.vectors,
            model_name=bundle.model_name,
            text_column="text_norm",
        )
        agreement = keyword_semantic_agreement(work)
        profile["embedding_model"] = bundle.model_name
        profile["n_clusters"] = int(clusters["cluster_id"].nunique()) if len(clusters) else 0
        profile["near_dup_share"] = float((work["max_nn_sim"] >= 0.80).mean()) if "max_nn_sim" in work else 0.0
        if "sem_bucket" in work.columns:
            profile["sem_bucket"] = work["sem_bucket"].value_counts().to_dict()

    # Drop list columns before CSV
    export = work.copy()
    for col in ("tokens", "emojis"):
        if col in export.columns:
            export[col] = export[col].map(lambda x: " ".join(x) if isinstance(x, list) else x)

    export_path = out / "corpus_enriched.csv"
    export.to_csv(export_path, index=False)

    if len(threads):
        threads.to_csv(out / "thread_stats.csv", index=False)
    if len(cooc):
        cooc.to_csv(out / "label_cooccurrence.csv", index=False)
    if len(temporal):
        temporal.to_csv(out / "temporal_profile.csv", index=False)
    if len(clusters):
        clusters.to_csv(out / "semantic_clusters.csv", index=False)
    if len(cluster_labels):
        cluster_labels.to_csv(out / "semantic_cluster_labels.csv", index=False)
    if len(neighbors):
        neighbors.to_csv(out / "semantic_neighbors.csv", index=False)
    if len(agreement):
        agreement.to_csv(out / "keyword_semantic_agreement.csv", index=False)

    (out / "top_terms.json").write_text(
        json.dumps(terms, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (out / "emoji_freq.json").write_text(
        json.dumps(emojis, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (out / "corpus_profile.json").write_text(
        json.dumps(profile, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8"
    )
    (out / "label_summary.json").write_text(
        json.dumps(labels, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    briefing = _write_briefing(
        out / "dashboard_briefing.md",
        profile=profile,
        terms=terms,
        emojis=emojis,
        cluster_labels=cluster_labels,
        cooc=cooc,
        labels=labels,
        agreement=agreement,
        skip_embeddings=skip_embeddings,
    )

    return {
        "n_docs": len(work),
        "enriched_csv": str(export_path),
        "briefing": str(briefing),
        "profile": profile,
        "used_embeddings": bundle is not None,
    }


def _write_briefing(
    path: Path,
    *,
    profile: dict,
    terms: list,
    emojis: list,
    cluster_labels: pd.DataFrame,
    cooc: pd.DataFrame,
    labels: dict,
    agreement: pd.DataFrame,
    skip_embeddings: bool,
) -> Path:
    lines = [
        "# MARS analysis — dashboard briefing",
        "",
        "Pipeline: preprocess → lexical cues → DIMA/DISARM keywords (if present) "
        "→ multilingual embeddings → semantic prototypes → clusters / neighbors.",
        "",
        "## Corpus snapshot",
        "",
        f"- Documents: {profile.get('n_docs')}",
        f"- Authors: {profile.get('n_authors')} (Gini={profile.get('author_concentration', {}).get('gini', 0):.3f}, "
        f"top1={profile.get('author_concentration', {}).get('top1_share', 0):.1%})",
        f"- Sources: {profile.get('by_source')}",
        f"- Types: {profile.get('by_type')}",
        f"- Declared languages: {profile.get('by_lang')}",
        f"- Detected languages: {profile.get('lang_detected')}",
        f"- Language mismatch rate: {profile.get('lang_mismatch_rate', 0):.1%}",
        f"- Gold buckets: {profile.get('by_gold_bucket')}",
        f"- Exact duplicate rows: {profile.get('exact_duplicate_rows')}",
        f"- Docs with emoji: {profile.get('emoji_docs_share', 0):.1%}",
        f"- Reply-depth histogram: {profile.get('reply_depth')}",
        "",
        "## Top content terms",
        "",
    ]
    for term, count in terms[:25]:
        lines.append(f"- {term}: {count}")
    if emojis:
        lines.extend(["", "## Top emojis", ""])
        for em, count in emojis[:15]:
            lines.append(f"- {em}: {count}")

    if not skip_embeddings:
        lines.extend(
            [
                "",
                "## Embeddings / semantics",
                "",
                f"- Model: `{profile.get('embedding_model')}`",
                f"- Clusters: {profile.get('n_clusters')}",
                f"- Near-duplicate share (sim≥0.80): {profile.get('near_dup_share', 0):.1%}",
                f"- Semantic soft buckets: {profile.get('sem_bucket')}",
                "",
            ]
        )
        if len(cluster_labels):
            lines.append("### Semantic clusters")
            lines.append("")
            for _, row in cluster_labels.iterrows():
                lines.append(
                    f"- Cluster {row['cluster_id']} (n={row['n_docs']}): {row['top_terms']}"
                )
                lines.append(f"  Example: {row['example_preview']}")
            lines.append("")
        if len(agreement):
            agree_rate = float(agreement["agree"].mean()) if len(agreement) else 0.0
            sem_only = float(agreement["sem_only"].mean()) if len(agreement) else 0.0
            lines.extend(
                [
                    "### Keyword vs semantic",
                    "",
                    f"- Share where semantic top ∈ keyword labels: {agree_rate:.1%}",
                    f"- Share semantic-only suggestions: {sem_only:.1%}",
                    "",
                ]
            )

    if labels:
        lines.extend(["", "## Automatic keyword labels", ""])
        for family, rows in labels.items():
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

    if len(cooc):
        lines.extend(["", "## Label co-occurrence (top pairs)", ""])
        for _, row in cooc.head(15).iterrows():
            lines.append(
                f"- {row['label_a']} + {row['label_b']}: n={row['count']}, jaccard={row['jaccard']:.2f}"
            )

    lines.extend(
        [
            "",
            "## Planned researcher views",
            "",
            "- Corpus overview (source / type / timeline)",
            "- Author concentration",
            "- Length, exact duplicates, semantic near-duplicates",
            "- Lexical terms + emoji + manosphere cues",
            "- DIMA / DISARM / extra frequencies + co-occurrence",
            "- Semantic clusters + prototype scores",
            "- Thread depth / roots with children",
            "- Gold vs auto (mock) + human labeling UI",
            "",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
