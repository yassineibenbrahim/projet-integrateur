# MARS — analysis

NLP / analytics layer on a mars-collect corpus (CSV or JSONL). Does not scrape.

Full feature list: **[FEATURES.md](FEATURES.md)**.

Depends on sibling package **`dima_auto/`** for keyword DIMA / DISARM / extra labels.

## Install

```bash
pip install -r analysis/requirements.txt
pip install -r dima_auto/requirements.txt
```

## Quick start

```bash
# optional: rebuild mock corpus
python analysis/scripts/build_mock_corpus.py

# run pipeline (labels + embeddings + tables)
python analysis/scripts/run_mvp_analysis.py

# labeling UI
streamlit run analysis/apps/labeling_ui.py
```

Useful flags: `--skip-labels`, `--skip-embeddings`, `--n-clusters N`, `-o DIR`.

## Layout

| Path | Role |
|---|---|
| `src/mars_analysis/` | Library (io, preprocess, eda, embeddings, semantics, analytics) |
| `scripts/` | Mock builder + pipeline CLI |
| `apps/labeling_ui.py` | Streamlit human review |
| `data/raw/mock_mars/` | Demo corpus + gold |
| `notebooks/` | Walkthrough / graph explanations |
| `slides_graphs/` | PNG figures for slides |
| `outputs/` | Generated tables (gitignored; recreate with the CLI) |

## Notebooks

- `notebooks/mars_analysis.ipynb` — analysis walkthrough  
- `notebooks/graphs_explained.ipynb` — charts + how to read them  

## References

- DIMA: https://github.com/M82-project/DIMA — Navigator: https://m82-project.github.io/DIMA/  
- DISARM-FR: https://github.com/VIGINUM-FR/DISARM-FR  
- DISARM (upstream): https://github.com/DISARMFoundation/DISARMframeworks  
