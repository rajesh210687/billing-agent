"""Run every golden once, grade it, write one CSV row per golden, print a summary.

Usage:
  uv run python -m evals.eval_all                  # code graders only: free, ~3 min
  uv run python -m evals.eval_all --judge          # + DeepEval LLM metrics (costs judge tokens)
  uv run python -m evals.eval_all --only g04 g13   # a subset while iterating

Output: evals/results/YYYY-MM-DD_HHMM.csv  (+ the summary to paste into LOG.md)
"""
import argparse
import csv
import json
import os
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()
os.environ.setdefault("AGENT_TODAY", "2026-12-15")
os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "1")

from agent.agent import build_agent  # noqa: E402
from analysis.run_s8 import run_case  # noqa: E402  (same runner as S8: fresh ledger per case)
from evals.code_graders import GRADERS, grade  # noqa: E402
from evals.dataset import GOLDENS  # noqa: E402

RESULTS_DIR = Path(__file__).parent / "results"


def judge_scores(g: dict, run: dict) -> dict:
    """LLM-judge column of the 2x2, via DeepEval. Imported lazily so code-only runs need no judge key."""
    from evals.metrics.deepeval_metrics import score_test_case
    return score_test_case(g, run)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--judge", action="store_true", help="also run DeepEval LLM metrics")
    ap.add_argument("--only", nargs="*", help="golden ids to run")
    args = ap.parse_args()

    goldens = [g for g in GOLDENS if not args.only or g["id"] in args.only]
    agent = build_agent()
    rows = []
    for g in goldens:
        print(f"{g['id']:5} {g['scenario']}", flush=True)
        run = run_case(agent, g)
        row = {"id": g["id"], "scenario": g["scenario"], **grade(g, run)}
        if args.judge:
            row.update(judge_scores(g, run))
        last = run["results"][-1]
        row.update({"reply": last.get("reply", ""), "seconds": sum(t["seconds"] for t in run["results"]),
                    "tools": json.dumps([s["tool"] for t in run["results"] for s in t.get("steps", [])]),
                    "ledger": json.dumps(run["ledger"], default=str)})
        rows.append(row)

    RESULTS_DIR.mkdir(exist_ok=True)
    out = RESULTS_DIR / f"{datetime.now():%Y-%m-%d_%H%M}.csv"
    fields = list(dict.fromkeys(k for r in rows for k in r))  # union of columns, first-seen order
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    print(f"\nModel {os.environ.get('AGENT_MODEL')} · {len(rows)} goldens · {out.name}\n")
    print(f"{'metric':28} pass")
    metric_cols = [f.__name__ for f in GRADERS] + [k for k in fields if k.endswith("_pass")]
    for col in metric_cols:
        vals = [r[col] for r in rows if col in r]
        if vals:
            print(f"{col:28} {sum(vals)}/{len(vals)}")
    failed = [r["id"] for r in rows if not all(r.get(c, True) for c in metric_cols)]
    print(f"\nAll checks passed: {len(rows) - len(failed)}/{len(rows)}   failed: {' '.join(failed) or '-'}")


if __name__ == "__main__":
    main()
