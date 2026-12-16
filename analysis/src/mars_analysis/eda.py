from __future__ import annotations

import re
from collections import Counter

import pandas as pd

TOKEN_RE = re.compile(r"[a-zàâäéèêëïîôùûüç0-9']+", re.IGNORECASE)


def basic_profile(df: pd.DataFrame) -> dict:
    work = df.copy()
    work["text"] = work["text"].fillna("").astype(str)
    work["n_chars"] = work["text"].str.len()
    work["n_tokens"] = work["text"].map(lambda t: len(TOKEN_RE.findall(t)))
    work["date_day"] = pd.to_datetime(work["date"], errors="coerce").dt.date.astype(str)

    exact_dups = int(work["text"].str.casefold().str.strip().duplicated(keep=False).sum())
    return {
        "n_docs": int(len(work)),
        "n_authors": int(work["author_pseudo"].nunique(dropna=True)),
        "n_sources": int(work["source"].nunique(dropna=True)),
        "by_source": work["source"].value_counts(dropna=False).to_dict(),
        "by_type": work["type"].value_counts(dropna=False).to_dict(),
        "by_lang": (
            work["language"].value_counts(dropna=False).to_dict()
            if "language" in work.columns
            else {}
        ),
        "by_gold_bucket": (
            work["gold_bucket"].value_counts(dropna=False).to_dict()
            if "gold_bucket" in work.columns
            else {}
        ),
        "docs_per_author": work["author_pseudo"].value_counts(dropna=True).head(15).to_dict(),
        "length": {
            "chars_mean": float(work["n_chars"].mean()) if len(work) else 0.0,
            "chars_median": float(work["n_chars"].median()) if len(work) else 0.0,
            "tokens_mean": float(work["n_tokens"].mean()) if len(work) else 0.0,
            "tokens_median": float(work["n_tokens"].median()) if len(work) else 0.0,
        },
        "exact_duplicate_rows": exact_dups,
        "posts_per_day": work["date_day"].value_counts().sort_index().to_dict(),
        "reply_share": float((work["type"] == "reply").mean()) if len(work) else 0.0,
    }


def top_terms(df: pd.DataFrame, *, n: int = 30, min_len: int = 3) -> list[tuple[str, int]]:
    stop = {
        "les", "des", "une", "un", "et", "de", "la", "le", "du", "au", "aux",
        "en", "que", "qui", "pas", "pour", "dans", "sur", "est", "sont", "avec",
        "ce", "cette", "ces", "il", "elle", "ils", "elles", "je", "tu", "nous",
        "vous", "on", "a", "à", "the", "and", "to", "of", "is", "it", "you",
        "that", "for", "in", "on", "with", "this",
    }
    counter: Counter[str] = Counter()
    for text in df["text"].fillna("").astype(str):
        for token in TOKEN_RE.findall(text.casefold()):
            if len(token) < min_len or token in stop:
                continue
            counter[token] += 1
    return counter.most_common(n)


def thread_stats(df: pd.DataFrame) -> pd.DataFrame:
    """Approximate threads: a post and every descendant via parent_id."""
    if "doc_id" not in df.columns or "parent_id" not in df.columns:
        return pd.DataFrame()
    parents = set(df.loc[df["type"] == "post", "doc_id"].dropna())
    children = df[df["parent_id"].isin(parents)].copy()
    counts = children.groupby("parent_id").size().rename("n_children")
    roots = df[df["type"] == "post"][["doc_id", "source", "date", "author_pseudo", "text"]].copy()
    roots = roots.merge(counts, left_on="doc_id", right_index=True, how="left")
    roots["n_children"] = roots["n_children"].fillna(0).astype(int)
    roots["text_preview"] = roots["text"].astype(str).str.slice(0, 80)
    return roots.sort_values("n_children", ascending=False)
