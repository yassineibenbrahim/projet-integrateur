"""Streamlit labeling UI for human review of auto DIMA / semantic labels.

Run from repo root (venv active):

    streamlit run analysis/apps/labeling_ui.py
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CSV = ROOT / "outputs" / "corpus_enriched.csv"
FALLBACK_CSV = ROOT / "outputs" / "corpus_labeled.csv"
ANNOTATIONS = ROOT / "outputs" / "annotations.jsonl"

BUCKETS = ["manosphere", "control", "meta", "ambiguous", "skip"]
TECH_OPTIONS = [
    "TE0424",
    "TE0414",
    "TE0422",
    "TE0423",
    "TE0251",
    "TE0211",
    "TE0212",
    "TE0222",
    "TE0314",
    "TE0321",
    "TE0231",
    "TE0241",
    "TE0132",
    "TE0413",
    "HIER_ALPHA_BETA",
    "AWAKENING_CUE",
    "SHAME_FAULT",
    "LONELINESS_LEVER",
    "VICTIM_MEN",
    "WOMEN_BLAME",
    "OVERGENERALISATION",
]


def _load_annotations(path: Path) -> dict[str, dict]:
    if not path.is_file():
        return {}
    out: dict[str, dict] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        out[str(row["doc_id"])] = row
    return out


def _append_annotation(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def _load_corpus(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    if "doc_id" not in df.columns or "text" not in df.columns:
        raise ValueError("CSV needs at least doc_id and text columns")
    return df


def _split_labels(value) -> list[str]:
    raw = str(value or "")
    if not raw or raw == "nan":
        return []
    return [x for x in raw.split("|") if x]


st.set_page_config(page_title="MARS labeling", layout="wide")
st.title("MARS labeling UI")
st.caption("Review auto keyword + semantic labels, set gold bucket, save JSONL annotations.")

with st.sidebar:
    st.header("Data")
    csv_path = st.text_input(
        "Corpus CSV",
        value=str(DEFAULT_CSV if DEFAULT_CSV.is_file() else FALLBACK_CSV),
    )
    ann_path = st.text_input("Annotations JSONL", value=str(ANNOTATIONS))
    filter_bucket = st.multiselect(
        "Filter gold_bucket (empty = all)",
        options=["manosphere", "control", "meta", "ambiguous"],
        default=[],
    )
    only_unlabeled = st.checkbox("Only docs without saved annotation", value=True)
    reload = st.button("Reload")

if "df" not in st.session_state or reload:
    try:
        st.session_state.df = _load_corpus(Path(csv_path))
        st.session_state.ann = _load_annotations(Path(ann_path))
        st.session_state.idx = 0
    except Exception as exc:
        st.error(f"Could not load corpus: {exc}")
        st.stop()

df = st.session_state.df
ann = st.session_state.ann

view = df.copy()
if filter_bucket and "gold_bucket" in view.columns:
    view = view[view["gold_bucket"].isin(filter_bucket)]
if only_unlabeled:
    view = view[~view["doc_id"].astype(str).isin(ann.keys())]
view = view.reset_index(drop=True)

st.sidebar.write(f"Queue: **{len(view)}** / {len(df)} docs")
st.sidebar.write(f"Saved annotations: **{len(ann)}**")

if len(view) == 0:
    st.success("Nothing left in the queue with current filters.")
    st.stop()

idx = int(st.session_state.get("idx", 0))
idx = max(0, min(idx, len(view) - 1))
st.session_state.idx = idx
row = view.iloc[idx]
doc_id = str(row["doc_id"])

col_nav1, col_nav2, col_nav3 = st.columns([1, 2, 1])
with col_nav1:
    if st.button("← Prev") and idx > 0:
        st.session_state.idx = idx - 1
        st.rerun()
with col_nav2:
    st.write(f"Document **{idx + 1} / {len(view)}** — `{doc_id}`")
with col_nav3:
    if st.button("Next →") and idx < len(view) - 1:
        st.session_state.idx = idx + 1
        st.rerun()

left, right = st.columns([1.4, 1])

with left:
    st.subheader("Text")
    meta_bits = [
        f"source={row.get('source')}",
        f"type={row.get('type')}",
        f"author={row.get('author_pseudo')}",
        f"date={row.get('date')}",
    ]
    if "language" in row:
        meta_bits.append(f"lang={row.get('language')}")
    if "lang_detected" in row and pd.notna(row.get("lang_detected")):
        meta_bits.append(f"detected={row.get('lang_detected')}")
    if "cluster_id" in row and pd.notna(row.get("cluster_id")):
        meta_bits.append(f"cluster={int(row['cluster_id'])}")
    st.caption(" · ".join(str(x) for x in meta_bits))
    st.text_area("message", value=str(row.get("text") or ""), height=280, label_visibility="collapsed")

    if "dima_evidence" in row and str(row.get("dima_evidence") or "") not in ("", "nan"):
        st.markdown("**DIMA evidence**")
        st.write(row["dima_evidence"])
    if "extra_evidence" in row and str(row.get("extra_evidence") or "") not in ("", "nan"):
        st.markdown("**Extra evidence**")
        st.write(row["extra_evidence"])
    if "nn_ids" in row and str(row.get("nn_ids") or "") not in ("", "nan"):
        st.markdown("**Semantic neighbors**")
        st.write(f"`{row['nn_ids']}` (sims={row.get('nn_sims')})")

with right:
    st.subheader("Auto signals")
    kw = _split_labels(row.get("dima_labels")) + _split_labels(row.get("extra_labels"))
    disarm = _split_labels(row.get("disarm_labels"))
    st.write("Keyword DIMA/extra:", ", ".join(kw) or "—")
    st.write("DISARM:", ", ".join(disarm) or "—")
    if "sem_top_label" in row:
        st.write(
            f"Semantic top: **{row.get('sem_top_label')}** "
            f"(score={float(row.get('sem_top_score') or 0):.3f})"
        )
    if "sem_bucket" in row:
        st.write(
            f"Semantic bucket: **{row.get('sem_bucket')}** "
            f"(score={float(row.get('sem_bucket_score') or 0):.3f})"
        )

    prior = ann.get(doc_id, {})
    default_bucket = prior.get("gold_bucket") or (
        str(row.get("gold_bucket")) if pd.notna(row.get("gold_bucket")) else "ambiguous"
    )
    if default_bucket not in BUCKETS:
        default_bucket = "ambiguous"

    gold = st.selectbox("Gold bucket", BUCKETS, index=BUCKETS.index(default_bucket))
    accepted = st.multiselect(
        "Accept / correct technique labels",
        options=TECH_OPTIONS,
        default=prior.get("accepted_labels") or [x for x in kw if x in TECH_OPTIONS],
    )
    rejected = st.multiselect(
        "Reject false positives",
        options=TECH_OPTIONS,
        default=prior.get("rejected_labels") or [],
    )
    note = st.text_area("Annotator note", value=prior.get("note") or "", height=80)
    annotator = st.text_input("Annotator id", value=prior.get("annotator") or "annotator_1")

    if st.button("Save annotation", type="primary"):
        payload = {
            "doc_id": doc_id,
            "gold_bucket": gold,
            "accepted_labels": accepted,
            "rejected_labels": rejected,
            "note": note,
            "annotator": annotator,
            "auto_dima_labels": _split_labels(row.get("dima_labels")),
            "auto_extra_labels": _split_labels(row.get("extra_labels")),
            "sem_top_label": row.get("sem_top_label") if "sem_top_label" in row else None,
            "sem_bucket": row.get("sem_bucket") if "sem_bucket" in row else None,
            "annotated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        _append_annotation(Path(ann_path), payload)
        st.session_state.ann[doc_id] = payload
        st.success(f"Saved `{doc_id}`")
        if idx < len(view) - 1:
            st.session_state.idx = idx + 1
        st.rerun()

st.divider()
st.caption(f"Annotations append-only → `{ann_path}`")
