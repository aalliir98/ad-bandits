"""Additional independent A/A batches, kept separate from the original analysis."""
import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from ..evaluation.benchmark import save
from .report import render
from .statistics import summarize
from .trial import trial


def control_pair(task):
    seed, days, per_day, policy = task
    rows, _ = trial(seed, days, per_day, policy, policy)
    return [dict(test="AA", **row) for row in rows]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=Path("output/phase5"))
    parser.add_argument("--batches", type=int, default=10)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    if min(args.batches, args.workers) < 1:
        parser.error("Use positive batches and workers")
    config = json.loads((args.folder / "config.json").read_text(encoding="utf-8"))
    n = config["seeds"]
    tasks = [(s, config["days"], config["per_day"], config["control"])
             for s in range(n, n*(args.batches+1))]
    if args.workers > 1:
        with ProcessPoolExecutor(args.workers) as pool:
            pairs = list(pool.map(control_pair, tasks))
    else:
        pairs = list(map(control_pair, tasks))
    rows = []
    for j in range(args.batches + 1):
        block = pairs[(j-1)*n:j*n] if j else pairs
        observations = [r for pair in block for r in pair]
        ipm = next(r for r in summarize(observations) if r["metric"] == "ipm")
        rows.append(dict(batch=j or "all", first_seed=observations[0]["seed"],
                         last_seed=observations[-1]["seed"], **ipm))
        print(f"A/A {j or 'all'}: {ipm['delta']:+.3f} IPM, p = {ipm['p_value']:.5f}")
    save(args.folder / "aa_check.csv", rows)
    save(args.folder / "aa_runs.csv", [r for pair in pairs for r in pair])
    config["aa_batches"] = args.batches
    (args.folder / "config.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    render(args.folder)


if __name__ == "__main__":
    main()
