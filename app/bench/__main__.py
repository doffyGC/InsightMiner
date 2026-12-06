"""
Run the cross-domain benchmark.

    python -m app.bench                 # heuristics only, no API calls
    python -m app.bench --llm           # semantic layer with the LLM (needs GROQ_API_KEY)
    python -m app.bench --dataset iot   # only datasets whose name contains "iot"
    python -m app.bench --export data/bench   # also write the CSVs, to try them in the chat
"""
import argparse
import json
import sys
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from app.bench import ENGINES, ratio, run_bench
from app.bench.datasets import all_datasets

RESULTS_DIR = Path("outputs") / "bench"


def main():
    parser = argparse.ArgumentParser(description="Cross-domain benchmark for InsightMiner.")
    parser.add_argument("--llm", action="store_true", help="use the LLM in the semantic layer")
    parser.add_argument("--dataset", default="", help="only datasets whose name contains this text")
    parser.add_argument("--export", metavar="DIR", help="write the benchmark CSVs to DIR")
    parser.add_argument("--engine", choices=ENGINES, default="insights",
                        help="insights = app.insights (default); profile = the old generate_insights profile")
    parser.add_argument("-v", "--verbose", action="store_true", help="show KPIs, notes and extra findings")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Windows consoles default to cp1252

    if args.export:
        Path(args.export).mkdir(parents=True, exist_ok=True)
        for d in all_datasets():
            print(f"wrote {d.write(Path(args.export))}")
        return

    results = run_bench(use_llm=args.llm, only=args.dataset, engine=args.engine)
    print(f"engine: {args.engine}\n")
    print(f"{'dataset':<24}{'rows':>7}  {'roles':>7}  {'agg':>6}  {'better':>7}  {'insights':>9}  {'extra':>5}  {'secs':>5}")
    totals = [0, 0, 0, 0]
    for r in results:
        s = r.semantics
        planted = len(r.insights.found) + len(r.insights.missed)
        found = f"{len(r.insights.found)}/{planted}" if planted else "-"
        print(f"{r.name:<24}{r.rows:>7}  {ratio(s.roles):>7}  {ratio(s.aggregation):>6}  "
              f"{ratio(s.higher_is_better):>7}  {found:>9}  {len(r.insights.extra):>5}  {r.seconds:>5.1f}")
        totals[0] += s.roles[0]; totals[1] += s.roles[1]
        totals[2] += len(r.insights.found); totals[3] += planted
    false_positives = [f for r in results for f in r.false_positives]
    print(f"\nroles {totals[0]}/{totals[1]} ({totals[0] / max(totals[1], 1):.0%}) · "
          f"planted insights found {totals[2]}/{totals[3]} ({totals[2] / max(totals[3], 1):.0%}) · "
          f"false patterns in pure noise: {len(false_positives)}")

    for r in results:
        problems = r.semantics.mistakes + [f"missed {f.describe()}" for f in r.insights.missed]
        problems += [f"FALSE POSITIVE {f.describe()}" for f in r.false_positives]
        problems += [f"detector error: {e}" for e in r.errors]
        if args.verbose:
            problems += [f"KPI {k}" for k in r.kpis] + [f"note: {n}" for n in r.notes]
            problems += [f"extra {f.describe()}" for f in r.insights.extra]
        if problems:
            print(f"\n{r.name} ({r.semantic_source}):")
            for p in problems:
                print(f"  - {p}")

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    path = RESULTS_DIR / f"bench-{'llm' if args.llm else 'heuristic'}-{datetime.now():%Y%m%d-%H%M%S}.json"
    path.write_text(json.dumps([asdict(r) for r in results], indent=2, default=str, ensure_ascii=False), encoding="utf-8")
    print(f"\nsaved {path}")


if __name__ == "__main__":
    main()
