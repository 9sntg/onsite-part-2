"""
Evaluation: submit ranked candidate IDs to the Mercor eval API.

Sends the top-k candidate _id values (from Turbopuffer) plus config path;
API returns scores and per-candidate breakdown (hard/soft criteria, final score).

When run_id is provided, each config's result is merged into results/<run_id>.json
so one file per run contains aggregated stats per role.
"""

import json
import os
from datetime import datetime, timezone

import requests

from utils import EVAL_URL

RESULTS_DIR = "results"


def _extract_role_stats(api_result: dict) -> dict:
    """Build per-role summary from one config's API response."""
    return {
        "config_name": api_result.get("config_name", ""),
        "num_candidates": api_result.get("num_candidates", 0),
        "average_final_score": api_result.get("average_final_score"),
        "hard_scores": api_result.get("average_hard_scores") or [],
        "soft_scores": api_result.get("average_soft_scores") or [],
    }


def _save_result_to_run(api_result: dict, run_id: str) -> None:
    """
    Merge this config's result into the run file results/<run_id>.json.
    Creates results/ if needed; creates or updates the run file.
    """
    os.makedirs(RESULTS_DIR, exist_ok=True)
    path = os.path.join(RESULTS_DIR, f"{run_id}.json")
    role_name = api_result.get("config_name", "").strip() or "unknown"
    role_stats = _extract_role_stats(api_result)

    if os.path.exists(path):
        with open(path, "r") as f:
            data = json.load(f)
    else:
        data = {
            "run_id": run_id,
            "run_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "by_role": {},
            "overall": {},
        }

    data["by_role"][role_name] = role_stats
    scores = [r.get("average_final_score") for r in data["by_role"].values() if r.get("average_final_score") is not None]
    data["overall"] = {
        "mean_final_score": round(sum(scores) / len(scores), 2) if scores else None,
        "roles_run": len(data["by_role"]),
    }

    with open(path, "w") as f:
        json.dump(data, f, indent=2)
    print(f"  Saved to {path}")


def submit_eval(
    config_path: str,
    object_ids: list[str],
    email: str,
    full_name: str | None = None,
    run_id: str | None = None,
) -> dict:
    """
    POST ranked candidate IDs to the Mercor evaluation endpoint.

    Args:
        config_path: Eval config name (e.g. "tax_lawyer.yml").
        object_ids: Ordered list of MongoDB _id strings (max 10 for submission).
        email: Auth email (same as Mercor comms); sent in Authorization header.
        full_name: Optional; if set, included in body for grading.
        run_id: Optional; if set, this config's result is merged into results/<run_id>.json.

    Returns:
        API response dict (config_name, average_final_score, individual_results, etc.).
    """
    if not object_ids:
        raise ValueError("object_ids must contain at least one candidate (eval API min is 1)")

    body: dict = {
        "config_path": config_path,
        "object_ids": object_ids,
    }
    if full_name:
        body["full_name"] = full_name

    resp = requests.post(
        EVAL_URL,
        headers={
            "Content-Type": "application/json",
            "Authorization": email,
        },
        json=body,
        timeout=30,
    )
    resp.raise_for_status()
    result = resp.json()
    print("  --- Evaluation result ---")
    print(json.dumps(result, indent=2))
    print("  -------------------------")

    if run_id:
        _save_result_to_run(result, run_id)
    return result
