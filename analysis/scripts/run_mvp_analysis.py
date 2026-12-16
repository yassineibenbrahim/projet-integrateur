#!/usr/bin/env python3
"""Run the AI/analysis pipeline on a CSV or JSONL corpus.

Steps:
1. Load the corpus (common Document schema).
2. Optionally call dima_auto featurize for DIMA / DISARM / extra columns.
3. Preprocess + lexical cues + multilingual embeddings + semantic prototypes.
4. Write enriched CSV, analytics tables, and a Markdown briefing.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(REPO / "dima_auto" / "src"))

from mars_analysis.analytics import run_full_analytics
from mars_analysis.embeddings import DEFAULT_MODEL
from mars_analysis.io import load_corpus, write_csv


def main() -> None:
    parser = argparse.ArgumentParser(description="MARS analysis MVP (embeddings + analytics)")
    parser.add_argument(
        "source",
        nargs="?",
        default=str(ROOT / "data" / "raw" / "mock_mars" / "corpus.jsonl"),
        help="mars-collect corpus.jsonl, or flat / labeled CSV",
    )
    parser.add_argument(
        "--gold",
        default=None,
        help="Optional gold.jsonl sidecar (default: gold.jsonl next to the corpus)",
    )
    parser.add_argument(
        "-o",
        "--output-dir",
        default=str(ROOT / "outputs"),
        help="Directory for processed tables and reports",
    )
    parser.add_argument(
        "--skip-labels",
        action="store_true",
        help="Do not run dima_auto featurize",
    )
    parser.add_argument(
        "--skip-embeddings",
        action="store_true",
        help="Skip sentence-transformers embeddings / semantic scores",
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help=f"sentence-transformers model (default: {DEFAULT_MODEL})",
    )
    parser.add_argument(
        "--n-clusters",
        type=int,
        default=None,
        help="KMeans cluster count (default: auto from corpus size)",
    )
    args = parser.parse_args()

    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)

    df = load_corpus(args.source, gold_path=args.gold)
    print(f"Loaded {len(df)} docs from {args.source}")

    if args.skip_labels or any(c.startswith("dima_TE") for c in df.columns):
        if any(c.startswith("dima_TE") for c in df.columns):
            print("Input already has DIMA columns — skipping featurize.")
        else:
            print("Skipped DIMA/DISARM labeling.")
        work = df
    else:
        from dima_auto.featurize import featurize

        tmp_in = out / "_tmp_for_featurize.csv"
        featurized_path = out / "corpus_labeled.csv"
        write_csv(df, tmp_in)
        summary = featurize(str(tmp_in), str(featurized_path), text_column="text")
        print(
            f"Featurized {summary['rows']} rows "
            f"({summary['flagged_dima']} with ≥1 DIMA label) → {featurized_path}"
        )
        work = load_corpus(featurized_path)
        tmp_in.unlink(missing_ok=True)

    result = run_full_analytics(
        work,
        output_dir=out,
        model_name=args.model,
        skip_embeddings=args.skip_embeddings,
        n_clusters=args.n_clusters,
    )
    print(f"Enriched corpus: {result['enriched_csv']}")
    print(f"Briefing: {result['briefing']}")
    print(f"Embeddings used: {result['used_embeddings']}")
    if result["used_embeddings"]:
        print(f"Model: {result['profile'].get('embedding_model')}")
        print(f"Clusters: {result['profile'].get('n_clusters')}")
        print(f"Near-dup share: {result['profile'].get('near_dup_share', 0):.1%}")


if __name__ == "__main__":
    main()
