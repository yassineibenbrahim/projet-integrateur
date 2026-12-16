# MARS analysis — feature reference

What `analysis/` offers. It does **not** scrape; it assumes a corpus already follows the mars-collect Document schema (`doc_id`, `text`, `author_pseudo`, `source`, `type`, `date`, `parent_id`, …).

Companion keyword labeler: `dima_auto/` ([DIMA](https://github.com/M82-project/DIMA), [DISARM-FR](https://github.com/VIGINUM-FR/DISARM-FR)).

---

## Pipeline overview

```
corpus (JSONL/CSV)
    → load (+ optional gold sidecar)
    → optional dima_auto featurize (DIMA / DISARM / extra)
    → preprocess + lexical cues
    → multilingual embeddings
    → semantic scores / clusters / neighbors
    → tables + briefing + enriched CSV
    → optional Streamlit labeling UI
```

Entry point: `scripts/run_mvp_analysis.py`.

---

## 1. I/O

| Feature | Description |
|---|---|
| Load JSONL Documents | Flatten mars-collect `Document` + `metadata` |
| Load flat CSV | Same columns already flattened |
| Gold sidecar | Merge `gold.jsonl` (`gold_bucket`, `topic_tag`) by `doc_id` |
| Write CSV | Enriched / intermediate tables |

Module: `mars_analysis.io`.

---

## 2. Preprocessing

| Feature | Description |
|---|---|
| Text normalize | Unicode NFKC, normalize spaces |
| Tokenize | Content tokens; drop short tokens + FR/EN stopwords |
| Length | `n_chars`, `n_tokens` |
| Language detect | `langdetect` → `lang_detected`, `lang_confidence` |
| Language mismatch | Declared `language` vs detected |
| Emoji extract / count | `emojis`, `n_emojis` |
| Text hash | For duplicate-style checks |

Module: `mars_analysis.preprocess`.

---

## 3. Non-semantic analytics (EDA)

| Feature | Description |
|---|---|
| Corpus overview | Counts by source, type, language, gold bucket, day |
| Author activity | Posts per author; top-1 / top-3 share; Gini |
| Top content terms | Frequency of content words |
| Exact duplicates | Casefold/strip duplicate rows |
| Lexical manosphere cues | Regex cues (pilule rouge, alpha/bêta, …) |
| Thread structure | Root posts ranked by #children (`parent_id`) |
| Reply depth | Depth 0 = root, then hops to parent |
| Temporal profile | Docs per day (+ optional gold breakdown) |
| Emoji frequencies | Top emojis in the corpus |

Modules: `mars_analysis.eda`, `dashboards`, `analytics`.

---

## 4. Keyword labeling (via `dima_auto`)

| Feature | Description |
|---|---|
| DIMA techniques | Selected official `TE****` scores + `dima_labels` + **evidence** spans |
| DIMA phases | Aggregated phase flags (DETECT / INFORM / MEMORISE / ACT) |
| DISARM (text-readable) | Selected `T****` scores + labels + evidence |
| Extra project cues | e.g. HIER_ALPHA_BETA, AWAKENING_CUE, WOMEN_BLAME, … |
| Label co-occurrence | Pairs of labels on the same message + Jaccard |
| Label summary | Hit-rate and mean score per technique column |

Important: DIMA = influence / cognitive **techniques**, not an ideology verdict “masculinist”.

---

## 5. Semantic analytics (embeddings)

Default model: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (FR + EN, similarity-oriented, local/CPU-friendly). TF-IDF fallback if sentence-transformers is unavailable.

| Feature | Description |
|---|---|
| Document embeddings | One vector per message; optional `embeddings.npz` cache |
| Semantic clusters | KMeans on embeddings (topic-like groups) |
| Cluster labels | Top content words + example preview per cluster |
| Near-duplicates | Nearest other messages by cosine similarity |
| Max neighbor similarity | Per-doc best twin score (`max_nn_sim`) |
| Technique prototypes | Cosine vs short French descriptions → `sem_TE****`, `sem_*` extras |
| Soft bucket | Closest of manosphere / control / meta → `sem_bucket` |
| Keyword ↔ semantic agreement | Overlap between rule labels and semantic top label |
| Gold vs soft bucket | Mock sanity crosstab (demo only) |

Modules: `mars_analysis.embeddings`, `semantics`, `analytics`.

---

## 6. Dashboards / reporting

| Feature | Description |
|---|---|
| Dashboard specs | Catalog of researcher views (overview, authors, labels, topics, …) |
| Markdown briefing | `dashboard_briefing.md` snapshot of current run |
| Profile JSON | `corpus_profile.json` |
| Side tables | threads, co-occurrence, clusters, neighbors, temporal, terms, … |

Module: `mars_analysis.dashboards` + `analytics.run_full_analytics`.

---

## 7. Labeling UI

| Feature | Description |
|---|---|
| Streamlit app | `apps/labeling_ui.py` |
| Review queue | Filter by gold bucket; skip already annotated |
| Show auto signals | Keyword labels, evidence, semantic top/bucket, neighbors |
| Human actions | Set gold bucket; accept / reject techniques; note; annotator id |
| Persist | Append-only `outputs/annotations.jsonl` |

---

## 8. Mock data & scripts

| Item | Role |
|---|---|
| `scripts/build_mock_corpus.py` | Build mars-collect-compatible mock + gold |
| `data/raw/mock_mars/` | `corpus.jsonl`, `gold.jsonl`, `corpus_flat.csv`, `manifest.json` |
| `scripts/run_mvp_analysis.py` | Full pipeline CLI |

CLI flags: `--skip-labels`, `--skip-embeddings`, `--model`, `--n-clusters`, `-o`.

---

## 9. Notebooks & slide figures

| Item | Role |
|---|---|
| `notebooks/mars_analysis.ipynb` | Analysis walkthrough |
| `notebooks/graphs_explained.ipynb` | Graphs + how to read them |
| `slides_graphs/` | PNG exports for presentations |

---

## 10. Typical outputs (generated under `outputs/`)

Regenerated by the pipeline (folder is gitignored):

| Output | Content |
|---|---|
| `corpus_labeled.csv` | + DIMA / DISARM / extra columns |
| `corpus_enriched.csv` | + preprocess, cues, clusters, `sem_*`, neighbors |
| `embeddings.npz` | Cached vectors |
| `semantic_*.csv` | Clusters / labels / neighbors |
| `keyword_semantic_agreement.csv` | Rule vs semantic overlap |
| `label_cooccurrence.csv` | Technique pairs |
| `thread_stats.csv` / `temporal_profile.csv` | Structure / time |
| `top_terms.json` / `emoji_freq.json` / `label_summary.json` | EDA summaries |
| `corpus_profile.json` / `dashboard_briefing.md` | Snapshot + briefing |
| `annotations.jsonl` | Human labels from the UI |

---

## Limits (for docs / oral)

- Demo scale mock ≠ production evaluation.
- Rules miss paraphrases; soft buckets can over-call manosphere.
- Soft bucket / gold crosstab is a sanity check, not a formal metric.
- DIMA hit ≠ final masculinist classification.
