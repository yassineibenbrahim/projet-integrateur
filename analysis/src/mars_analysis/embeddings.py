"""Sentence embeddings, similarity, and semantic clustering."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

DEFAULT_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


@dataclass
class EmbeddingBundle:
    model_name: str
    vectors: np.ndarray  # (n, d), L2-normalized
    doc_ids: list[str]

    def cosine_matrix(self) -> np.ndarray:
        return self.vectors @ self.vectors.T


_MODEL = None
_MODEL_NAME: str | None = None


def sentence_transformers_available() -> bool:
    try:
        import sentence_transformers  # noqa: F401

        return True
    except ImportError:
        return False


def load_model(model_name: str = DEFAULT_MODEL):
    global _MODEL, _MODEL_NAME
    if _MODEL is not None and _MODEL_NAME == model_name:
        return _MODEL
    from sentence_transformers import SentenceTransformer

    _MODEL = SentenceTransformer(model_name)
    _MODEL_NAME = model_name
    return _MODEL


def encode_texts(
    texts: list[str],
    *,
    model_name: str = DEFAULT_MODEL,
    batch_size: int = 32,
    normalize: bool = True,
) -> np.ndarray:
    if sentence_transformers_available() and model_name != "tfidf-fallback":
        model = load_model(model_name)
        vectors = model.encode(
            texts,
            batch_size=batch_size,
            show_progress_bar=len(texts) > 64,
            convert_to_numpy=True,
            normalize_embeddings=normalize,
        )
        return np.asarray(vectors, dtype=np.float32)
    return _tfidf_encode(texts, normalize=normalize)


def _tfidf_encode(texts: list[str], *, normalize: bool = True) -> np.ndarray:
    """Local fallback when sentence-transformers / torch is unavailable."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.preprocessing import normalize as sk_normalize

    vectorizer = TfidfVectorizer(max_features=2048, ngram_range=(1, 2), min_df=1)
    matrix = vectorizer.fit_transform(texts)
    dense = matrix.toarray().astype(np.float32)
    if normalize:
        dense = sk_normalize(dense, norm="l2", axis=1)
    return dense


def embed_corpus(
    df: pd.DataFrame,
    *,
    text_column: str = "text_norm",
    model_name: str = DEFAULT_MODEL,
    cache_path: str | Path | None = None,
) -> EmbeddingBundle:
    """Embed documents; optionally cache vectors next to outputs."""
    if text_column not in df.columns:
        text_column = "text"
    texts = df[text_column].fillna("").astype(str).tolist()
    doc_ids = df["doc_id"].astype(str).tolist() if "doc_id" in df.columns else [str(i) for i in range(len(df))]

    cache = Path(cache_path) if cache_path else None
    if cache is not None and cache.is_file():
        payload = np.load(cache, allow_pickle=True)
        if list(payload["doc_ids"]) == doc_ids and str(payload["model_name"]) == model_name:
            return EmbeddingBundle(
                model_name=model_name,
                vectors=payload["vectors"].astype(np.float32),
                doc_ids=list(payload["doc_ids"]),
            )

    used_model = model_name if sentence_transformers_available() else "tfidf-fallback"
    if used_model != model_name:
        print(f"sentence-transformers unavailable — using {used_model}")
    vectors = encode_texts(texts, model_name=used_model)
    bundle = EmbeddingBundle(model_name=used_model, vectors=vectors, doc_ids=doc_ids)
    if cache is not None:
        cache.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(
            cache,
            vectors=vectors,
            doc_ids=np.array(doc_ids),
            model_name=np.array(used_model),
        )
    return bundle


def cluster_documents(
    bundle: EmbeddingBundle,
    *,
    n_clusters: int | None = None,
    random_state: int = 0,
) -> pd.DataFrame:
    """KMeans on embeddings → soft topics for small multilingual corpora."""
    from sklearn.cluster import KMeans

    n = len(bundle.doc_ids)
    if n == 0:
        return pd.DataFrame(columns=["doc_id", "cluster_id", "cluster_distance"])
    if n_clusters is None:
        n_clusters = max(2, min(6, int(round(np.sqrt(n)))))
    n_clusters = max(1, min(n_clusters, n))

    km = KMeans(n_clusters=n_clusters, n_init=10, random_state=random_state)
    labels = km.fit_predict(bundle.vectors)
    centers = km.cluster_centers_
    # Re-normalize centers for cosine distance
    norms = np.linalg.norm(centers, axis=1, keepdims=True)
    norms = np.clip(norms, 1e-8, None)
    centers = centers / norms
    dists = 1.0 - np.sum(bundle.vectors * centers[labels], axis=1)
    return pd.DataFrame(
        {
            "doc_id": bundle.doc_ids,
            "cluster_id": labels.astype(int),
            "cluster_distance": dists.astype(float),
        }
    )


def nearest_neighbors(
    bundle: EmbeddingBundle,
    *,
    top_k: int = 3,
    min_sim: float = 0.55,
) -> pd.DataFrame:
    """Pair each doc with its most similar other docs (semantic near-duplicates)."""
    sim = bundle.cosine_matrix()
    n = sim.shape[0]
    rows = []
    for i in range(n):
        order = np.argsort(-sim[i])
        picked = []
        for j in order:
            if i == j:
                continue
            score = float(sim[i, j])
            if score < min_sim:
                break
            picked.append((bundle.doc_ids[j], score))
            if len(picked) >= top_k:
                break
        rows.append(
            {
                "doc_id": bundle.doc_ids[i],
                "nn_ids": "|".join(p[0] for p in picked),
                "nn_sims": "|".join(f"{p[1]:.3f}" for p in picked),
                "max_nn_sim": picked[0][1] if picked else 0.0,
            }
        )
    return pd.DataFrame(rows)


def cluster_term_labels(
    df: pd.DataFrame,
    clusters: pd.DataFrame,
    *,
    top_n: int = 8,
) -> pd.DataFrame:
    """Label each cluster with its most frequent content tokens."""
    from collections import Counter

    from mars_analysis.preprocess import tokenize

    work = df.merge(clusters, on="doc_id", how="inner")
    rows = []
    for cid, group in work.groupby("cluster_id"):
        counter: Counter[str] = Counter()
        for text in group["text"].fillna("").astype(str):
            counter.update(tokenize(text))
        terms = ", ".join(t for t, _ in counter.most_common(top_n))
        rows.append(
            {
                "cluster_id": int(cid),
                "n_docs": int(len(group)),
                "top_terms": terms,
                "example_doc_id": str(group["doc_id"].iloc[0]),
                "example_preview": str(group["text"].iloc[0])[:120],
            }
        )
    return pd.DataFrame(rows).sort_values("n_docs", ascending=False)
