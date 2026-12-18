"""Run online A/B plus matched A/A simulations and save a Persian report."""
import argparse
import json
import platform
from concurrent.futures import ProcessPoolExecutor
from math import ceil
from pathlib import Path

import numpy as np

from ..evaluation.benchmark import save
from ..world import WINDOW
from .statistics import (ALPHA, ANALYSIS_SEED, BOOTSTRAPS, POWER, SWAPS, mean_curves,
                         sample_size, summarize)
from .trial import FACTORIES, experiment


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--control", choices=FACTORIES, default="ContextualTS")
    parser.add_argument("--variant", choices=FACTORIES, default="ContextualTS-joint")
    parser.add_argument("--days", type=int, default=14)
    parser.add_argument("--per-day", type=int, default=1000, help="Total across arms, even")
    parser.add_argument("--seeds", type=int, default=40)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--baseline", type=float, default=.025, help="Planning install rate")
    parser.add_argument("--lift", type=float, default=.05, help="Planning relative increase")
    parser.add_argument("--out", type=Path, default=Path("output/phase5"))
    args = parser.parse_args()
    if args.seeds < 2 or min(args.days, args.workers, args.per_day) < 1 or args.per_day % 2:
        parser.error("Use 2+ seeds, positive days and workers, and positive even daily traffic")
    try:
        n = sample_size(args.baseline, args.lift)
    except ValueError as exc:
        parser.error(str(exc))
    config = dict(control=args.control, variant=args.variant, seeds=args.seeds, days=args.days,
                  per_day=args.per_day, window=WINDOW, primary="ipm", alpha=ALPHA,
                  bootstrap=BOOTSTRAPS, swaps=SWAPS if args.seeds > 14 else 2**args.seeds,
                  analysis_seed=ANALYSIS_SEED, baseline=args.baseline, lift=args.lift,
                  power=POWER, fixed_n_per_arm=n, fixed_days=ceil(2*n/args.per_day),
                  python=platform.python_version(), numpy=np.__version__)
    tasks = [(s, args.days, args.per_day, args.control, args.variant) for s in range(args.seeds)]
    if args.workers > 1:
        with ProcessPoolExecutor(args.workers) as pool:
            batches = list(pool.map(experiment, tasks))
    else:
        batches = list(map(experiment, tasks))
    runs = [r for batch in batches for trial, _ in batch for r in trial]
    curves = [r for batch in batches for _, days in batch for r in days]
    summary = summarize(runs)
    out = args.out
    out.mkdir(exist_ok=True, parents=True)
    save(out / "runs.csv", runs)
    save(out / "summary.csv", summary)
    save(out / "daily.csv", mean_curves(curves))
    (out / "config.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    for s in summary:
        if s["metric"] == "ipm":
            print(f"{s['test']} mature IPM B-A = {s['delta']:+.3f}, "
                  f"95% CI [{s['low']:.3f}, {s['high']:.3f}], p = {s['p_value']:.5f}")
    print(f"Fixed-rate planning reference: {n:,} per arm")
    from .report import render
    print(render(out))


if __name__ == "__main__":
    main()
