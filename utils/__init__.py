"""
Shared constants and helpers for retrieval and evaluation.
"""

import os

from dotenv import load_dotenv

load_dotenv()

EVAL_URL = "https://mercor-dev--search-eng-interview.modal.run/evaluate"
TOP_K = 10  # number to submit to eval API
RETRIEVE_TOP_K = 20  # retrieve more, then rerank and take top TOP_K to submit


def get_env(name: str) -> str:
    """Read required env var; exit with message if missing."""
    val = os.environ.get(name)
    if not val:
        raise SystemExit(f"Missing env: {name}")
    return val


def object_ids_from_rows(rows, top_k: int = TOP_K) -> list[str]:
    """Extract MongoDB _id from Turbopuffer result rows (supports Row or dict)."""
    ids = []
    for r in rows[:top_k]:
        oid = getattr(r, "id", None) or (r.get("id") if isinstance(r, dict) else None)
        if oid:
            ids.append(str(oid))
    return ids
