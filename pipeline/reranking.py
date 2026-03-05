"""
Re-ranking: enforce hard criteria (structured rules), then Voyage rerank API.

Flow:
  1. Filter rows by the 5 structured hard rules (required_degrees, min_exp_years_bucket,
     title_keywords_any, fos_keywords_any, country_allowed) from utils.criteria.
  2. If none pass, return original rows to avoid empty submission.
  3. Build query string from description + hard/soft criteria text.
  4. Voyage rerank the passing rows; return in relevance order.
"""

import voyageai

from utils import get_env
from utils.criteria import STRUCTURED_RULES


# -----------------------------------------------------------------------------
# Helpers: row attribute access (Turbopuffer returns Row objects or dicts)
# -----------------------------------------------------------------------------


def _get_attr(row, key: str, default=None):
    """Get attribute from a Turbopuffer result row (Row object or dict)."""
    if hasattr(row, key):
        return getattr(row, key, default)
    return row.get(key, default) if isinstance(row, dict) else default


def _text_for_keywords(row) -> str:
    """Combined text from summary and list fields, for keyword checks (lowercase)."""
    parts = []
    summary = _get_attr(row, "rerankSummary") or ""
    if summary:
        parts.append(summary)
    for key in ("exp_titles", "deg_fos"):
        val = _get_attr(row, key)
        if isinstance(val, list):
            parts.extend(str(v) for v in val)
        elif val:
            parts.append(str(val))
    return " ".join(parts).lower()


# -----------------------------------------------------------------------------
# Hard-criteria filter (5 structured rules only)
# -----------------------------------------------------------------------------


def _row_passes_hard(row, rules: dict) -> bool:
    """
    True if row satisfies all configured hard rules for this config.
    Only the 5 supported attributes are checked; missing keys are skipped.
    """
    if not rules:
        return True

    # 1. required_degrees: at least one of these in deg_degrees
    required_degrees = rules.get("required_degrees")
    if required_degrees:
        degrees = _get_attr(row, "deg_degrees") or []
        if not isinstance(degrees, list):
            degrees = [degrees] if degrees else []
        deg_set = {str(d).lower().strip() for d in degrees}
        if not any(rd.lower() in deg_set for rd in required_degrees):
            return False

    # 2. min_exp_years_bucket: at least one role with this many years (bucket 1, 3, 5, 10)
    min_bucket = rules.get("min_exp_years_bucket")
    if min_bucket is not None:
        exp_years = _get_attr(row, "exp_years") or []
        if not isinstance(exp_years, list):
            exp_years = [exp_years] if exp_years else []
        try:
            buckets = [int(y) for y in exp_years if str(y).strip().isdigit()]
        except (ValueError, TypeError):
            buckets = []
        if buckets and not any(b >= min_bucket for b in buckets):
            return False

    # 3. title_keywords_any: at least one keyword in titles or summary
    title_kw = rules.get("title_keywords_any")
    if title_kw:
        text = _text_for_keywords(row)
        if not any(kw.lower() in text for kw in title_kw):
            return False

    # 4. fos_keywords_any: at least one keyword in field of study or summary
    fos_kw = rules.get("fos_keywords_any")
    if fos_kw:
        text = _text_for_keywords(row)
        if not any(kw.lower() in text for kw in fos_kw):
            return False

    # 5. country_allowed: country must be in the list
    country_allowed = rules.get("country_allowed")
    if country_allowed:
        country = (_get_attr(row, "country") or "").strip()
        if not country:
            return False
        country_lower = country.lower()
        if not any(c.strip().lower() == country_lower for c in country_allowed):
            return False

    return True


def _apply_hard_filter(rows: list, config_path: str) -> list:
    """Return only rows that pass all structured hard rules for this config."""
    rules = STRUCTURED_RULES.get(config_path) or {}
    return [r for r in rows if _row_passes_hard(r, rules)]


# -----------------------------------------------------------------------------
# Voyage rerank API call
# -----------------------------------------------------------------------------


def _voyage_rerank(rows: list, query: str) -> list:
    """
    Call Voyage rerank API: score each (query, document) and return rows in relevance order.

    Documents are taken from each row's rerankSummary (the same text that was embedded for the index).
    """
    if not rows:
        return rows

    documents = []
    for r in rows:
        summary = _get_attr(r, "rerankSummary") or ""
        documents.append(summary if summary else "No summary available.")

    client = voyageai.Client(api_key=get_env("VOYAGE_API_KEY"))
    reranking = client.rerank(
        query=query,
        documents=documents,
        model="rerank-2",
        top_k=len(documents),
    )

    index_order = [r.index for r in reranking.results]
    return [rows[i] for i in index_order if i < len(rows)]


# -----------------------------------------------------------------------------
# Public API: rerank(rows, query_text, config_path, hard_criteria, soft_criteria, strategies)
# -----------------------------------------------------------------------------

# Supported strategy identifiers (used by main.py CLI)
RERANK_STRATEGY_HARD = "hard"
RERANK_STRATEGY_VOYAGE = "voyage"
RERANK_STRATEGIES = (RERANK_STRATEGY_HARD, RERANK_STRATEGY_VOYAGE)


def rerank(
    rows,
    query_text: str,
    config_path: str,
    hard_criteria: list,
    soft_criteria: list,
    strategies: list[str] | None = None,
):
    """
    Re-rank using the selected strategies. If strategies is None or empty, returns rows unchanged.

    Strategies:
      - "hard": filter by structured hard rules (5 rules from utils.criteria).
      - "voyage": reorder by Voyage rerank API (query + criteria text).

    Order of application: hard filter first (if requested), then Voyage rerank (if requested).
    If no rows pass the hard filter when "hard" is used, original rows are returned to avoid empty submission.
    """
    if not strategies:
        return list(rows)

    current = list(rows)
    use_hard = RERANK_STRATEGY_HARD in strategies
    use_voyage = RERANK_STRATEGY_VOYAGE in strategies

    if use_hard:
        current = _apply_hard_filter(current, config_path)
        if not current:
            return list(rows)

    if use_voyage:
        query_with_criteria = query_text
        if hard_criteria or soft_criteria:
            query_with_criteria += "\n\nMust have: " + " ".join(hard_criteria)
            if soft_criteria:
                query_with_criteria += "\nNice to have: " + " ".join(soft_criteria)
        current = _voyage_rerank(current, query_with_criteria)

    return current
