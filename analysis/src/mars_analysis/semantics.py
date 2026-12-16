"""Semantic scoring: embed technique prototypes and compare to documents."""

from __future__ import annotations

import numpy as np
import pandas as pd

from mars_analysis.embeddings import (
    DEFAULT_MODEL,
    encode_texts,
    sentence_transformers_available,
)

# Short French/English prototypes — meaning of the cue, not keyword lists.
# Used only for cosine similarity; DIMA codes themselves stay official.
PROTOTYPES: dict[str, str] = {
    # DIMA (selected)
    "TE0424": "Offre limitée, places limitées, agit maintenant avant que ça ferme, urgence artificielle.",
    "TE0414": "Opportunité unique, ne rate pas ta chance, dernière occasion, FOMO.",
    "TE0422": "Un expert, un docteur, une étude scientifique le confirme, appel à l'autorité.",
    "TE0423": "Chiffres précis, statistiques impressionnantes, pourcentages pour convaincre.",
    "TE0251": "Tout le monde sait déjà, consensus social, opinion majoritaire présentée comme évidence.",
    "TE0211": "Deux choses liées sans preuve, corrélation présentée comme cause.",
    "TE0212": "Une anecdote personnelle présentée comme preuve générale.",
    "TE0222": "Répétition du même message pour le faire paraître vrai.",
    "TE0314": "Simplification extrême, tout est noir ou blanc, pas de nuance.",
    "TE0321": "Cadre idéologique, vision du monde à adopter, nouvelle grille de lecture.",
    "TE0231": "Généralisation abusive: toutes les femmes, tous les hommes, toujours, jamais.",
    "TE0241": "Fausse dichotomie: soit tu es avec nous, soit tu es contre.",
    "TE0132": "Négativité, danger, catastrophe, biais vers le pire.",
    "TE0413": "Flatterie, tu es spécial, tu as compris ce que les autres ne voient pas.",
    # Extra manosphere cues
    "HIER_ALPHA_BETA": "Hiérarchie masculine alpha et bêta, statut, dominance entre hommes.",
    "AWAKENING_CUE": "Réveille-toi, ouvre les yeux, prends la pilule rouge, éveil idéologique.",
    "SHAME_FAULT": "C'est ta faute si tu es seul, honte, responsabilisation humiliantes.",
    "LONELINESS_LEVER": "Tu es seul, isolé, personne ne t'aime, levier émotionnel de solitude.",
    "VICTIM_MEN": "Les hommes sont les vraies victimes, dernière minorité opprimée.",
    "WOMEN_BLAME": "Les femmes sont à blâmer, elles ne cherchent que le statut ou l'argent.",
    "OVERGENERALISATION": "Toujours, jamais, toutes, tous — affirmation totale sans exception.",
    # Soft buckets for triage
    "BUCKET_MANOSPHERE": (
        "Discours masculiniste: pilule rouge, alpha bêta, blâme des femmes, "
        "solitude masculine, éveil, hiérarchie sexuelle."
    ),
    "BUCKET_CONTROL": (
        "Contenu neutre sans rhétorique masculiniste: vie quotidienne, sport, cuisine, humour anodin."
    ),
    "BUCKET_META": (
        "Discussion sur l'analyse, les méthodes, les étiquettes, le projet de recherche lui-même."
    ),
}

SEMANTIC_DIMA = [k for k in PROTOTYPES if k.startswith("TE")]
SEMANTIC_EXTRA = [
    k
    for k in PROTOTYPES
    if k
    in {
        "HIER_ALPHA_BETA",
        "AWAKENING_CUE",
        "SHAME_FAULT",
        "LONELINESS_LEVER",
        "VICTIM_MEN",
        "WOMEN_BLAME",
        "OVERGENERALISATION",
    }
]
SEMANTIC_BUCKETS = ["BUCKET_MANOSPHERE", "BUCKET_CONTROL", "BUCKET_META"]


def _prototype_matrix(keys: list[str], model_name: str) -> tuple[list[str], np.ndarray]:
    texts = [PROTOTYPES[k] for k in keys]
    vectors = encode_texts(texts, model_name=model_name)
    return keys, vectors


def semantic_scores(
    doc_vectors: np.ndarray,
    *,
    keys: list[str] | None = None,
    model_name: str = DEFAULT_MODEL,
    threshold: float = 0.35,
    doc_texts: list[str] | None = None,
) -> pd.DataFrame:
    """Cosine similarity of each document to each prototype.

    Returns columns `sem_<KEY>` in [0, 1] (shifted from cosine) and
    `sem_top_label` / `sem_top_score` for the best non-bucket key when available.
    """
    keys = keys or list(PROTOTYPES.keys())
    use_st = sentence_transformers_available() and model_name != "tfidf-fallback"
    if use_st:
        proto_keys, proto_vecs = _prototype_matrix(keys, model_name)
        sims = doc_vectors @ proto_vecs.T
    else:
        # TF-IDF must share one vocabulary between docs and prototypes.
        if doc_texts is None:
            raise ValueError("doc_texts required for TF-IDF semantic scoring")
        from mars_analysis.embeddings import _tfidf_encode

        proto_keys = keys
        proto_texts = [PROTOTYPES[k] for k in keys]
        joint = _tfidf_encode(list(doc_texts) + proto_texts)
        n = len(doc_texts)
        doc_vectors = joint[:n]
        proto_vecs = joint[n:]
        sims = doc_vectors @ proto_vecs.T
    # Map cosine [-1,1] roughly to [0,1] for readability
    scores = np.clip((sims + 1.0) / 2.0, 0.0, 1.0)

    data: dict[str, np.ndarray] = {}
    for j, key in enumerate(proto_keys):
        data[f"sem_{key}"] = scores[:, j].astype(float)

    # Best technique-like label (exclude buckets for top technique)
    tech_idx = [i for i, k in enumerate(proto_keys) if not k.startswith("BUCKET_")]
    if tech_idx:
        tech_scores = scores[:, tech_idx]
        best_j = np.argmax(tech_scores, axis=1)
        best_scores = tech_scores[np.arange(len(tech_scores)), best_j]
        data["sem_top_label"] = np.array([proto_keys[tech_idx[j]] for j in best_j])
        data["sem_top_score"] = best_scores.astype(float)
        data["sem_top_hit"] = (best_scores >= threshold).astype(int)
    else:
        data["sem_top_label"] = np.array([""] * len(doc_vectors))
        data["sem_top_score"] = np.zeros(len(doc_vectors))
        data["sem_top_hit"] = np.zeros(len(doc_vectors), dtype=int)

    # Soft bucket from semantic prototypes
    bucket_idx = [i for i, k in enumerate(proto_keys) if k.startswith("BUCKET_")]
    if bucket_idx:
        b_scores = scores[:, bucket_idx]
        b_best = np.argmax(b_scores, axis=1)
        data["sem_bucket"] = np.array(
            [proto_keys[bucket_idx[j]].replace("BUCKET_", "").lower() for j in b_best]
        )
        data["sem_bucket_score"] = b_scores[np.arange(len(b_scores)), b_best].astype(float)

    return pd.DataFrame(data)


def attach_semantic_scores(
    df: pd.DataFrame,
    doc_vectors: np.ndarray,
    *,
    model_name: str = DEFAULT_MODEL,
    threshold: float = 0.35,
    text_column: str = "text_norm",
) -> pd.DataFrame:
    col = text_column if text_column in df.columns else "text"
    doc_texts = df[col].fillna("").astype(str).tolist()
    scores = semantic_scores(
        doc_vectors,
        model_name=model_name,
        threshold=threshold,
        doc_texts=doc_texts,
    )
    out = df.copy().reset_index(drop=True)
    return pd.concat([out, scores.reset_index(drop=True)], axis=1)


def keyword_semantic_agreement(df: pd.DataFrame) -> pd.DataFrame:
    """Compare keyword DIMA/extra hits with semantic top label (when both present)."""
    rows = []
    for _, row in df.iterrows():
        kw = set()
        for col in ("dima_labels", "extra_labels"):
            raw = str(row.get(col) or "")
            if raw and raw != "nan":
                kw.update(x for x in raw.split("|") if x)
        sem = str(row.get("sem_top_label") or "")
        hit = bool(row.get("sem_top_hit"))
        rows.append(
            {
                "doc_id": row.get("doc_id"),
                "keyword_labels": "|".join(sorted(kw)),
                "sem_top_label": sem,
                "sem_top_score": float(row.get("sem_top_score") or 0),
                "agree": int(hit and sem in kw) if kw else 0,
                "sem_only": int(hit and sem and sem not in kw),
                "kw_only": int(bool(kw) and (not hit or sem not in kw)),
            }
        )
    return pd.DataFrame(rows)
