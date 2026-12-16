from __future__ import annotations

import csv
import json
from pathlib import Path

import pandas as pd


def load_corpus(
    path: str | Path,
    *,
    gold_path: str | Path | None = None,
) -> pd.DataFrame:
    """Load a MARS corpus from mars-collect JSONL/JSON, or a flat CSV.

    JSONL must follow Document schema v1.0 (mars_collect.schema.Document).
    Optional gold sidecar: JSONL with {doc_id, gold_bucket, topic_tag}.
    """
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(path)
    suffix = path.suffix.lower()
    if suffix == ".csv":
        df = pd.read_csv(path)
    elif suffix in {".jsonl", ".json"}:
        if suffix == ".jsonl" or _looks_jsonl(path):
            rows = [
                json.loads(line)
                for line in path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            df = _flatten_documents(rows)
        else:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("posts"), list):
                data = data["posts"]
            if not isinstance(data, list):
                raise ValueError("JSON must be a list of documents or {\"posts\": [...]}.")
            df = _flatten_documents(data)
    else:
        raise ValueError("Supported inputs: .csv, .jsonl, .json")

    resolved_gold = _resolve_gold_path(path, gold_path)
    if resolved_gold is not None:
        gold = _load_gold(resolved_gold)
        df = df.merge(gold, on="doc_id", how="left", suffixes=("", "_gold"))
        if "gold_bucket_gold" in df.columns:
            df["gold_bucket"] = df["gold_bucket"].fillna(df["gold_bucket_gold"])
            df = df.drop(columns=["gold_bucket_gold"])
        if "topic_tag_gold" in df.columns:
            df["topic_tag"] = df["topic_tag"].fillna(df["topic_tag_gold"])
            df = df.drop(columns=["topic_tag_gold"])
    return df


def _resolve_gold_path(corpus_path: Path, gold_path: str | Path | None) -> Path | None:
    if gold_path is not None:
        path = Path(gold_path)
        return path if path.is_file() else None
    candidates = [
        corpus_path.with_name("gold.jsonl"),
        corpus_path.parent / "gold.jsonl",
        corpus_path.with_name("mock_corpus_gold.jsonl"),
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def _load_gold(path: Path) -> pd.DataFrame:
    rows = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    return pd.DataFrame(rows)[["doc_id", "gold_bucket", "topic_tag"]].drop_duplicates("doc_id")


def _looks_jsonl(path: Path) -> bool:
    first = next((line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()), "")
    return first.startswith("{") and not first.startswith("[")


def _flatten_documents(rows: list[dict]) -> pd.DataFrame:
    flat = []
    for row in rows:
        meta = row.get("metadata") or {}
        if not isinstance(meta, dict):
            meta = {}
        flat.append(
            {
                "doc_id": row.get("doc_id") or row.get("id"),
                "source": row.get("source"),
                "type": row.get("type"),
                "text": row.get("text") or row.get("content") or row.get("body") or "",
                "author_pseudo": row.get("author_pseudo") or row.get("author"),
                "date": row.get("date"),
                "parent_id": row.get("parent_id"),
                "language": meta.get("language") or row.get("language") or row.get("lang"),
                "like_count": meta.get("like_count") or row.get("like_count"),
                "reply_count": meta.get("reply_count") or row.get("reply_count"),
                "view_count": meta.get("view_count") or row.get("view_count"),
                "comment_count": meta.get("comment_count") or row.get("comment_count"),
                "gold_bucket": row.get("gold_bucket") or meta.get("gold_bucket"),
                "topic_tag": row.get("topic_tag") or meta.get("topic_tag"),
                "schema_version": row.get("schema_version"),
                "tool": row.get("tool"),
                "tool_version": row.get("tool_version"),
            }
        )
    return pd.DataFrame(flat)


def write_csv(df: pd.DataFrame, path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, quoting=csv.QUOTE_MINIMAL)
