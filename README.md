# Mercor Candidate Search Pipeline

Retrieval, re-ranking, and evaluation pipeline over Mercor’s off-platform search data. The system queries a Turbopuffer collection of ~100K–200K user profiles, optionally re-ranks candidates, and submits results to Mercor’s evaluation API for scoring.

---

## Overview

**Goals:**

1. **Query** a read-only Turbopuffer (TPUF) collection of user profiles using natural-language configs.
2. **Re-rank** initial hits (optional) via structured hard-criteria filtering and/or Voyage AI’s rerank API.
3. **Evaluate** by submitting ranked candidate IDs to Mercor’s live API; scores are returned per config and written to `results/` per run.

**Pipeline (per config):**

```
Query text → Embed (Voyage) → Vector search (Turbopuffer) → [Optional re-rank] → Top 10 IDs → Eval API → results/<run_id>.json
```

---

## Architecture

| Component | Role |
|-----------|------|
| **`main.py`** | CLI and orchestration: config selection, env, run_id, loop over configs (retrieve → rerank → submit). |
| **`pipeline/retrieve.py`** | Embeds the query with Voyage `voyage-3`, runs ANN search on Turbopuffer, returns rows with full attributes. |
| **`pipeline/reranking.py`** | Re-ranking strategies: **hard** (structured rules filter) and **voyage** (Voyage rerank API). Configurable per run. |
| **`pipeline/evaluate.py`** | POSTs ranked `object_ids` to the eval API; prints response and merges per-config results into `results/<run_id>.json`. |
| **`utils/`** | Shared constants (`EVAL_URL`, `TOP_K`, `RETRIEVE_TOP_K`), env helper, `object_ids_from_rows`, configs, and structured criteria. |

---

## Retrieval

- **Embedding:** Query text is embedded with **Voyage AI `voyage-3`** (1024 dims), matching the index.
- **Vector search:** Turbopuffer is queried with `rank_by=("vector", "ANN", embeddings)` so results are ordered by **embedding similarity** (e.g. cosine/dot product) between the query vector and each profile’s stored vector (from `rerankSummary` at index time).
- **Retrieve vs submit:** We retrieve **20** candidates (`RETRIEVE_TOP_K`) to give re-ranking a larger pool; we then take the **top 10** after re-ranking and submit those to the eval API (`TOP_K=10`). If re-ranking is disabled, the first 10 retrieval results are submitted as-is.

---

## Re-ranking

Re-ranking is **optional**. You can skip it (`--no-rerank`) or choose which strategies to run (`--rerank-strategy`).

| Strategy | Description |
|----------|-------------|
| **`hard`** | Filter by **5 structured hard rules** from `utils/criteria.py`: `required_degrees`, `min_exp_years_bucket`, `title_keywords_any`, `fos_keywords_any`, `country_allowed`. Rows that fail any rule are dropped. If none pass, the original rows are returned so we still submit something. |
| **`voyage`** | Call **Voyage AI rerank API** (`rerank-2`) with the query plus “Must have” / “Nice to have” criteria text. Documents are each row’s `rerankSummary`; results are reordered by relevance. |

- **Order of application:** Hard filter first (if used), then Voyage rerank (if used).
- **Design choice:** Hard/soft criteria from the configs are free text. We only enforce a **small set of structured rules** (the 5 above) so the system stays maintainable; the rest is left to the Voyage reranker via the enriched query.

---

## Evaluation Configs

- **10 public configs** are defined in `utils/configs.py`: `(config_path, natural_language_query, hard_criteria, soft_criteria)`.
- Each config has a `.yml` path (e.g. `tax_lawyer.yml`), a natural-language description (used as the retrieval query), and lists of hard and soft criteria (from the evaluation criteria sheet).
- You must **submit on all 10 configs** for a full evaluation run (`python main.py --all`).

---

## Environment and Setup

Create a `.env` in the project root (see `.env.example` or instructions) with:

- `TURBOPUFFER_API_KEY` – Turbopuffer API key.
- `VOYAGE_API_KEY` – Voyage AI (embed + rerank).
- `MERCOR_EMAIL` – Email used for Mercor; sent in the eval API `Authorization` header (required for submission).
- `MERCOR_FULL_NAME` – Optional; included in the eval request body for grading.

Install dependencies:

```bash
pip install -r requirements.txt
```

---

## CLI Usage

- **Single config:**  
  `python main.py --config <name>`  
  Example: `python main.py --config tax_lawyer` (name without `.yml`).

- **All 10 configs:**  
  `python main.py --all`

- **Dry run (no eval POST):**  
  `python main.py --config tax_lawyer --dry-run`

- **No re-ranking (use retrieval order only):**  
  `python main.py --all --no-rerank`

- **Explicit re-rank strategies:**  
  `python main.py --all --rerank-strategy hard --rerank-strategy voyage`  
  Default when neither `--no-rerank` nor `--rerank-strategy` is set: **both** `hard` and `voyage`.

You cannot use both `--no-rerank` and `--rerank-strategy` in the same run.

---

## Results

For each run that performs eval (non–dry-run), a single JSON file is written under **`results/`** with filename **`<run_id>.json`** (e.g. `2026-03-04T23-54-18Z.json`). `run_id` is a UTC timestamp. The file is created on the first config and **updated** as each subsequent config is evaluated in the same run.

Structure:

- **`run_id`** – Timestamp id for the run.
- **`run_at`** – ISO timestamp when the run file was started.
- **`by_role`** – One entry per config (key = config name, e.g. `tax_lawyer.yml`): `config_name`, `num_candidates`, `average_final_score`, `hard_scores`, `soft_scores`.
- **`overall`** – `mean_final_score` (average of per-config final scores), `roles_run` (number of configs in this run).

The `results/` directory is in `.gitignore` by default; remove it from `.gitignore` if you want to track result files.

---

## Design Considerations

- **Retrieve 20, submit 10:** Improves re-ranking quality by giving the reranker a larger candidate set before taking the top 10 for the API.
- **Structured hard rules (5 only):** Full hard/soft criteria are unstructured. We map a subset to structured checks (degrees, exp bucket, title/fos keywords, country) so we can enforce must-haves without building a large, brittle rule set. Other requirements are communicated to the Voyage reranker via the query text.
- **Fallback when hard filter removes everyone:** If the hard filter would leave zero candidates, we return the original retrieval list so we still submit 10 IDs and get a score (rather than failing or submitting nothing).
- **One JSON file per run:** Aggregating all configs into a single `results/<run_id>.json` keeps one run’s metrics together and makes it easy to compare runs (e.g. no-rerank vs full rerank) by comparing different result files.
