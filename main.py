"""
Entry point: run retrieval, re-ranking, and evaluation for Mercor search task.

Pipeline per config: retrieve top-k from Turbopuffer → Voyage rerank → submit
top 10 object_ids to the eval API (or skip submit when --dry-run).

Usage:
  Set TURBOPUFFER_API_KEY, VOYAGE_API_KEY, MERCOR_EMAIL, and optionally
  MERCOR_FULL_NAME in .env.

  python main.py --config tax_lawyer   # single config
  python main.py --all                 # all 10 configs
  python main.py --config tax_lawyer --dry-run   # no eval POST
  python main.py --config tax_lawyer --no-rerank   # skip rerank, use retrieval order
  python main.py --all --rerank-strategy hard --rerank-strategy voyage   # explicit strategies
"""

import argparse
import os
from datetime import datetime, timezone

from pipeline import RERANK_STRATEGIES, rerank, submit_eval, retrieve_top_k
from utils import get_env, object_ids_from_rows, RETRIEVE_TOP_K, TOP_K
from utils.configs import CONFIGS


def main():
    # -------------------------------------------------------------------------
    # CLI: require either --config <name> or --all
    # -------------------------------------------------------------------------
    parser = argparse.ArgumentParser(
        description="Retrieve candidates, re-rank with Voyage, submit to Mercor eval API",
    )
    parser.add_argument(
        "--config",
        type=str,
        help="Single config name without .yml (e.g. tax_lawyer, mechanical_engineers)",
    )
    parser.add_argument("--all", action="store_true", help="Run all 10 configs")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run retrieve + rerank only; do not POST to eval API",
    )
    parser.add_argument(
        "--no-rerank",
        action="store_true",
        help="Skip reranking; use raw retrieval order for submission",
    )
    parser.add_argument(
        "--rerank-strategy",
        choices=RERANK_STRATEGIES,
        action="append",
        dest="rerank_strategies",
        metavar="STRATEGY",
        help="Rerank strategy to apply (repeat for multiple): %(choices)s. Default if not set: both.",
    )
    args = parser.parse_args()

    if not args.config and not args.all:
        parser.error("Use --config <name> or --all")
    if args.no_rerank and args.rerank_strategies:
        parser.error("Do not use both --no-rerank and --rerank-strategy")

    # Rerank: none, or selected strategies (default: hard + voyage)
    if args.no_rerank:
        rerank_strategies = []
    elif args.rerank_strategies:
        rerank_strategies = args.rerank_strategies
    else:
        rerank_strategies = list(RERANK_STRATEGIES)

    # -------------------------------------------------------------------------
    # Env: email required for eval; full_name optional (for grader)
    # -------------------------------------------------------------------------
    email = get_env("MERCOR_EMAIL") if not args.dry_run else None
    full_name = os.environ.get("MERCOR_FULL_NAME", "").strip() or None

    # -------------------------------------------------------------------------
    # Config selection: full list or single config by name
    # -------------------------------------------------------------------------
    configs_to_run: list = []
    if args.all:
        configs_to_run = CONFIGS
    else:
        name = args.config.strip().lower().removesuffix(".yml")
        for item in CONFIGS:
            path = item[0]
            if path.replace(".yml", "") == name:
                configs_to_run = [item]
                break
        if not configs_to_run:
            raise SystemExit(f"Unknown config: {args.config}")

    # -------------------------------------------------------------------------
    # Run pipeline for each config: retrieve → rerank → object_ids → submit
    # One run_id per invocation (when not dry-run) so results/<run_id>.json aggregates all configs.
    # -------------------------------------------------------------------------
    run_id = (
        datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%M-%SZ")
        if not args.dry_run
        else None
    )
    print(f"Rerank: {'off' if not rerank_strategies else ', '.join(rerank_strategies)}")
    for config_path, query_text, hard_criteria, soft_criteria in configs_to_run:
        print(f"Config: {config_path}")

        # Retrieve up to RETRIEVE_TOP_K (e.g. 20) from Turbopuffer via vector search
        rows = retrieve_top_k(query_text, top_k=RETRIEVE_TOP_K)
        if len(rows) < RETRIEVE_TOP_K:
            print(f"  (retrieved {len(rows)} profiles, requested up to {RETRIEVE_TOP_K})")

        # Re-rank (optional): apply selected strategies or skip
        rows = rerank(
            rows,
            query_text,
            config_path,
            hard_criteria,
            soft_criteria,
            strategies=rerank_strategies,
        )

        # Take first TOP_K (10) ids for submission; API accepts 1–10 per request
        object_ids = object_ids_from_rows(rows)
        print(f"  Top {len(object_ids)} ids: {object_ids[:3]}...")

        if not object_ids:
            print("  WARNING: No candidates to submit (retrieval returned none). Skipping eval.")
            continue
        if len(object_ids) < TOP_K:
            print(f"  NOTE: Submitting {len(object_ids)} candidates (private score prefers {TOP_K}).")

        if args.dry_run:
            print("  (dry-run: skipping eval POST)")
            continue

        # POST to Mercor eval API; evaluate.py prints the result and writes to results/<run_id>.json
        submit_eval(config_path, object_ids, email, full_name=full_name, run_id=run_id)


if __name__ == "__main__":
    main()
