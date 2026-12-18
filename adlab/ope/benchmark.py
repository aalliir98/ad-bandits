"""Paired offline policy evaluation with optional public click samples."""
import argparse
import json
import platform
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from ..evaluation.benchmark import interval, save
from .estimators import METHODS
from .simulation import LOGGERS, TS_DRAWS, experiment

BOOTSTRAPS = 5000


def summarize(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["logger"], row["policy"]].append(row)
    summary = []
    rng = np.random.default_rng(42)
    for (logger, policy), runs in groups.items():
        for method in METHODS:
            valid = [r for r in runs if r[method] is not None]
            n = len(valid)
            result = dict(logger=logger, policy=policy, method=method, seeds=n,
                          missing=len(runs)-n,
                          ess=np.mean([r["ess"] for r in runs]),
                          max_weight=max(r["max_weight"] for r in runs),
                          mean_weight=np.mean([r["mean_weight"] for r in runs]))
            stats = dict.fromkeys(("estimate", "truth", "realized", "bias", "bias_low",
                                   "bias_high", "mae", "rmse", "delta_mae_vs_ips",
                                   "delta_low", "delta_high"))
            if n:
                truth = np.array([r["expected_ipm"] for r in valid])
                estimates = np.array([r[method] for r in valid])
                errors = estimates - truth
                delta = abs(errors) - abs(np.array([r["IPS"] for r in valid]) - truth)
                stats.update(estimate=estimates.mean(), truth=truth.mean(),
                             realized=np.mean([r["realized_ipm"] for r in valid]),
                             bias=errors.mean(), mae=abs(errors).mean(),
                             rmse=np.sqrt(np.mean(errors**2)), delta_mae_vs_ips=delta.mean())
                if n >= 2:
                    indices = rng.integers(n, size=(BOOTSTRAPS, n))
                    _, _, stats["bias_low"], stats["bias_high"] = interval(errors, indices)
                    _, _, stats["delta_low"], stats["delta_high"] = interval(delta, indices)
            summary.append({**result, **stats})
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("output/phase4"))
    parser.add_argument("--days", type=int, default=14)
    parser.add_argument("--train-days", type=int, default=3)
    parser.add_argument("--per-day", type=int, default=1000)
    parser.add_argument("--seeds", type=int, default=20)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--data", type=Path, help="Directory containing the three public samples")
    parser.add_argument("--download", action="store_true", help="Fetch and verify public samples")
    args = parser.parse_args()
    if min(args.train_days, args.days, args.per_day, args.seeds, args.workers) < 1:
        parser.error("Days, traffic, seeds and workers must be positive")
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    config = dict(days=args.days, train_days=args.train_days, per_day=args.per_day,
                  seeds=args.seeds, ts_draws=TS_DRAWS,
                  bootstrap=BOOTSTRAPS, loggers={k: v.tolist() for k, v in LOGGERS.items()},
                  python=platform.python_version(), numpy=np.__version__, sources={})
    if args.data or args.download:
        from .real import evaluate_samples, prepare
        folder = args.data or Path("output/phase4-data")
        config["sources"] = prepare(folder, args.download)
        real = evaluate_samples(folder)
    tasks = [(s, args.train_days, args.days, args.per_day) for s in range(args.seeds)]
    if args.workers > 1:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            batches = list(pool.map(experiment, tasks))
    else:
        batches = list(map(experiment, tasks))
    rows = [r for batch, _ in batches for r in batch]
    save(out / "runs.csv", rows)
    save(out / "summary.csv", summarize(rows))
    save(out / "example.csv", batches[0][1])
    if config["sources"]:
        save(out / "clicks.csv", real)
    (out / "config.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    from .report import render
    render(out)
    print(f"Saved {len(rows)} paired policy runs and offline report to {out}")


if __name__ == "__main__":
    main()
