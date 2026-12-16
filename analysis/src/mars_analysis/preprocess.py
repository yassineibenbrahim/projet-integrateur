"""Light preprocessing for already-cleaned mars-collect text."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter

import pandas as pd

try:
    from langdetect import DetectorFactory, detect_langs

    DetectorFactory.seed = 0
    _HAS_LANGDETECT = True
except ImportError:  # pragma: no cover
    _HAS_LANGDETECT = False

try:
    import emoji as emoji_lib

    _HAS_EMOJI = True
except ImportError:  # pragma: no cover
    _HAS_EMOJI = False

TOKEN_RE = re.compile(r"[a-zàâäéèêëïîôùûüç0-9']+", re.IGNORECASE)
WS_RE = re.compile(r"\s+")

FR_STOP = {
    "les", "des", "une", "un", "et", "de", "la", "le", "du", "au", "aux",
    "en", "que", "qui", "pas", "pour", "dans", "sur", "est", "sont", "avec",
    "ce", "cette", "ces", "il", "elle", "ils", "elles", "je", "tu", "nous",
    "vous", "on", "a", "à", "ne", "se", "sa", "son", "ses", "mon", "ton",
    "mais", "ou", "où", "donc", "car", "ni", "par", "plus", "tout", "tous",
    "toute", "toutes", "comme", "aussi", "très", "bien", "fait", "faire",
    "être", "avoir", "peut", "peut-être", "sans", "sous", "entre", "chez",
    "the", "and", "to", "of", "is", "it", "you", "that", "for", "in", "on",
    "with", "this", "are", "was", "be", "as", "at", "or", "not", "from",
}


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "")
    text = text.replace("\u00a0", " ").replace("\u202f", " ")
    text = WS_RE.sub(" ", text).strip()
    return text


def tokenize(text: str, *, min_len: int = 3, drop_stop: bool = True) -> list[str]:
    tokens = [t.casefold() for t in TOKEN_RE.findall(text or "")]
    out = []
    for tok in tokens:
        if len(tok) < min_len:
            continue
        if drop_stop and tok in FR_STOP:
            continue
        out.append(tok)
    return out


def detect_language(text: str) -> tuple[str | None, float | None]:
    if not _HAS_LANGDETECT:
        return None, None
    sample = (text or "").strip()
    if len(sample) < 20:
        return None, None
    try:
        langs = detect_langs(sample)
        if not langs:
            return None, None
        top = langs[0]
        return top.lang, float(top.prob)
    except Exception:
        return None, None


def extract_emojis(text: str) -> list[str]:
    if not text:
        return []
    if _HAS_EMOJI:
        return [item["emoji"] for item in emoji_lib.emoji_list(text)]
    # Fallback: rough unicode emoji ranges
    return [ch for ch in text if ord(ch) > 0x1F300]


def enrich_documents(df: pd.DataFrame) -> pd.DataFrame:
    """Add normalized text, tokens, language guess, emoji counts, length."""
    work = df.copy()
    work["text"] = work["text"].fillna("").astype(str)
    work["text_norm"] = work["text"].map(normalize_text)
    work["tokens"] = work["text_norm"].map(tokenize)
    work["n_chars"] = work["text_norm"].str.len()
    work["n_tokens"] = work["tokens"].map(len)
    langs = work["text_norm"].map(detect_language)
    work["lang_detected"] = langs.map(lambda x: x[0])
    work["lang_confidence"] = langs.map(lambda x: x[1])
    if "language" in work.columns:
        declared = work["language"].fillna("").astype(str).str.lower()
        detected = work["lang_detected"].fillna("").astype(str).str.lower()
        work["lang_mismatch"] = (declared != "") & (detected != "") & (declared != detected)
    else:
        work["lang_mismatch"] = False
    work["emojis"] = work["text"].map(extract_emojis)
    work["n_emojis"] = work["emojis"].map(len)
    work["text_hash"] = work["text_norm"].str.casefold().map(hash)
    return work


def term_frequencies(df: pd.DataFrame, *, n: int = 50) -> list[tuple[str, int]]:
    counter: Counter[str] = Counter()
    col = "tokens" if "tokens" in df.columns else None
    if col:
        for toks in df[col]:
            counter.update(toks or [])
    else:
        for text in df["text"].fillna("").astype(str):
            counter.update(tokenize(text))
    return counter.most_common(n)


def emoji_frequencies(df: pd.DataFrame, *, n: int = 30) -> list[tuple[str, int]]:
    counter: Counter[str] = Counter()
    col = "emojis" if "emojis" in df.columns else None
    if col:
        for items in df[col]:
            counter.update(items or [])
    else:
        for text in df["text"].fillna("").astype(str):
            counter.update(extract_emojis(text))
    return counter.most_common(n)
