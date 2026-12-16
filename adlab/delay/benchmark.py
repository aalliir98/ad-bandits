"""Run both phase-three experiments and generate a self-contained Persian report."""
import argparse
import json
import platform
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from ..evaluation.benchmark import interval, save
from ..world import WINDOW
from .evaluation import BINS, forecast, online, walkthrough
from .models import MAX_EM_STEPS, METHODS, PRIOR, PSEUDOCOUNT, RIDGE

BOOTSTRAP = 10000
BOOT_SEED = 2026


def experiment(task):
    seed, days, test_days, per_day = task
    pred, reliability, snapshots, examples = forecast(seed, days, test_days, per_day)
    decisions, curves = online(seed, days, per_day)
    tables = dict(predictions=pred, calibration=reliability, snapshots=snapshots,
                  runs=decisions, curves=curves)
    if examples:
        tables["risk"], tables["delay"] = examples
    return tables


def summarize(tables, seeds):
    samples = np.random.default_rng(BOOT_SEED).integers(seeds, size=(BOOTSTRAP, seeds))
    summary, paired = [], []
    for task, metrics, ref in (
        ("predictions", ("log_loss", "brier", "ece", "predicted", "actual"), "naive"),
        ("runs", ("ipm", "regret", "installs", "expected_ipm", "best_pct"), "wait")
    ):
        groups = defaultdict(dict)
        for row in tables[task]:
            key = row.get("policy", "CVR"), row["method"]
            groups[key][row["seed"]] = row
        for (policy, method), group in groups.items():
            for metric in metrics:
                values = np.array([group[s][metric] for s in range(seeds)])
                tag = dict(policy=policy, method=method, metric=metric)
                avg, sd, lo, hi = interval(values, samples)
                summary.append(dict(**tag, mean=avg, sd=sd, lo=lo, hi=hi))
                if method == ref or policy == "Oracle":
                    continue
                refs = [ref]
                if method == "joint":
                    refs.extend(["weighted", "mature"])
                for reference in refs:
                    base = groups[policy, reference]
                    diff = values - [base[s][metric] for s in range(seeds)]
                    avg, sd, lo, hi = interval(diff, samples)
                    paired.append(dict(**tag, reference=reference, diff=avg, sd=sd, lo=lo, hi=hi))
    return summary, paired


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=14, help="Serving days and first train cutoff")
    parser.add_argument("--test-days", type=int, default=7)
    parser.add_argument("--per-day", type=int, default=1000)
    parser.add_argument("--seeds", type=int, default=20)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--out", type=Path, default=Path("output/phase3"))
    args = parser.parse_args()
    if args.seeds < 2 or min(args.days, args.test_days, args.per_day, args.workers) < 1:
        parser.error("Use at least two seeds and positive dimensions")
    tasks = [(s, args.days, args.test_days, args.per_day) for s in range(args.seeds)]
    tables = defaultdict(list)
    pool = ProcessPoolExecutor(args.workers) if args.workers > 1 else None
    try:
        results = pool.map(experiment, tasks) if pool else map(experiment, tasks)
        for number, result in enumerate(results, 1):
            for name, rows in result.items():
                tables[name].extend(rows)
            print(f"{number}/{args.seeds} paired seeds", flush=True)
    finally:
        if pool:
            pool.shutdown()
    tables["summary"], tables["paired"] = summarize(tables, args.seeds)
    example = walkthrough()
    if example:
        tables["walkthrough"] = example
    args.out.mkdir(exist_ok=True, parents=True)
    for name, rows in tables.items():
        save(args.out / (name + ".csv"), rows)
    config = dict(days=args.days, test_days=args.test_days, per_day=args.per_day,
                  seeds=args.seeds, seed_start=0, window=WINDOW, methods=METHODS,
                  bootstrap=BOOTSTRAP, bootstrap_seed=BOOT_SEED, bins=BINS.tolist(),
                  prior_logits=PRIOR.tolist(), ridge=RIDGE, pseudocount=PSEUDOCOUNT,
                  em_steps=MAX_EM_STEPS, python=platform.python_version(), numpy=np.__version__)
    (args.out / "config.json").write_text(json.dumps(config, indent=2)+"\n", encoding="utf-8")
    for row in tables["summary"]:
        if row["metric"] in ("log_loss", "ipm"):
            print(f"{row['policy']:14} {row['method']:9} {row['metric']:9} {row['mean']:.6f}")
    from .report import render
    print(render(args.out))


if __name__ == "__main__":
    main()
