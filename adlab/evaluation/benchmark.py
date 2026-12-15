"""Run paired phase-two experiments and save reproducible CSV tables."""
import argparse
import csv
import json
import platform
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from ..experiment import MODES, UniformRandom, simulate
from ..metrics import Oracle, regret, rates
from ..policies import Greedy, EpsilonGreedy, UCB1, ThompsonSampling, LinUCB, ContextualTS
from ..policies.classic import INDEX
from ..world import ADS, INTERESTS

EPSILONS = (.01, .05, .1, .2, .3)
POLICIES = {
    "Random": UniformRandom,
    "Greedy": Greedy,
    **{f"EG-{e:.2f}": (lambda e=e: EpsilonGreedy(e)) for e in EPSILONS},
    "UCB1": UCB1,
    "Thompson": ThompsonSampling,
    "LinUCB": LinUCB,
    "ContextualTS": ContextualTS,
    "Oracle": Oracle,
}
METRICS = ("installs", "ipm", "ctr_pct", "regret", "best_pct", "off_greedy_pct",
           "expected_ipm", "known_at_stop", "pending_at_stop")


def measure(run, days):
    """Attribute rewards to serving days after the last label has arrived."""
    if len(run.impressions) != len(run.feedback) or run.daily[-1].pending:
        raise ValueError("Incomplete follow-up")
    labels = {f.impression.request_id: f.installed for f in run.feedback}
    by_day = np.zeros((days, 7))
    counts = dict.fromkeys(INDEX, 0)
    segments = {k: [0, 0] for k in INTERESTS}
    for i in run.impressions:
        k = INDEX[i.ad]
        gap = regret(i.context, k)
        y = labels[i.request_id]
        row = by_day[i.day - 1]
        row[0] += 1
        row[1] += y
        row[2] += i.clicked
        row[3] += gap
        row[4] += gap == 0
        row[5] += bool(i.off_greedy)
        row[6] += rates(i.context)[k]
        counts[i.ad] += 1
        segment = segments[i.context.interest]
        segment[0] += 1
        segment[1] += y

    tracked = run.impressions[0].off_greedy is not None
    curve = []
    for day, (n, y, clicks, gap, best, deviations, expected) in enumerate(by_day.cumsum(0), 1):
        today = by_day[day - 1]
        curve.append(dict(day=day, installs=int(y), ipm=1000*y/n, ctr_pct=100*clicks/n,
                          regret=gap, best_pct=100*best/n,
                          off_greedy_pct=100*deviations/n if tracked else None,
                          expected_ipm=1000*expected/n,
                          daily_best_pct=100*today[4]/today[0],
                          daily_off_pct=100*today[5]/today[0] if tracked else None,
                          daily_cvr_pct=100*today[1]/today[0]))
    final = {k: curve[-1][k] for k in METRICS if k in curve[-1]}
    final.update(known_at_stop=sum(d.installs_received for d in run.daily[:days]),
                 pending_at_stop=run.daily[days-1].pending)
    final.update({f"share_{ad}": 100*c/n for ad, c in counts.items()})
    for key, (size, installed) in segments.items():
        final[key + "_n"] = size
        final[key + "_installs"] = installed
    return final, curve


def experiment(task):
    seed, mode, name, days, per_day = task
    policy = POLICIES[name]()
    run = simulate(policy, days=days, per_day=per_day, seed=seed, mode=mode)
    final, curve = measure(run, days)
    return dict(seed=seed, mode=mode, policy=name, **final), curve


def interval(values, indices):
    """Percentile bootstrap of the seed mean, with paired indices for contrasts."""
    x = np.asarray(values, dtype=float)
    low, high = np.quantile(x[indices].mean(axis=1), [.025, .975])
    return float(x.mean()), float(x.std(ddof=1)), float(low), float(high)


def summarize(rows, curves, seeds):
    groups = defaultdict(list)
    for row in rows:
        groups[row["mode"], row["policy"]].append(row)
    samples = np.random.default_rng(2026).integers(seeds, size=(10000, seeds))
    summary, daily = [], []
    for (mode, name), group in groups.items():
        result = dict(mode=mode, policy=name)
        for key in METRICS:
            if group[0][key] is None:
                result.update({key+s: None for s in ("", "_sd", "_lo", "_hi")})
                continue
            avg, sd, low, high = interval([r[key] for r in group], samples)
            result.update({key: avg, key+"_sd": sd, key+"_lo": low, key+"_hi": high})
        for ad in ADS:
            key = "share_" + ad.name
            result[key] = float(np.mean([r[key] for r in group]))
        for s in INTERESTS:
            n = sum(r[s+"_n"] for r in group)
            result[s] = 1000*sum(r[s+"_installs"] for r in group)/n if n else None
        summary.append(result)
        for day_rows in zip(*curves[mode, name]):
            avg = {k: float(np.mean([r[k] for r in day_rows])) if v is not None else None
                   for k, v in day_rows[0].items()}
            daily.append(dict(mode=mode, policy=name, **avg))
    paired = []
    for (mode, name), group in groups.items():
        refs = [(mode, "Random"), (mode, "LinUCB")]
        if mode == "delayed":
            refs.extend([("same_day", name), ("immediate", name)])
        for ref in refs:
            if ref == (mode, name) or ref not in groups:
                continue
            base = {r["seed"]: r["ipm"] for r in groups[ref]}
            delta = [r["ipm"] - base[r["seed"]] for r in group]
            avg, sd, low, high = interval(delta, samples)
            paired.append(dict(mode=mode, policy=name, ref_mode=ref[0], ref_policy=ref[1],
                               ipm_diff=avg, sd=sd, lo=low, hi=high))
    return summary, daily, paired


def save(path, records):
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=14)
    parser.add_argument("--per-day", type=int, default=1000)
    parser.add_argument("--seeds", type=int, default=20)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--out", type=Path, default=Path("output/phase2"))
    args = parser.parse_args()
    if args.seeds < 2 or min(args.days, args.per_day, args.workers) < 1:
        parser.error("Use at least two seeds and positive dimensions")
    tasks = [(s, m, p, args.days, args.per_day)
             for s in range(args.seeds) for m in MODES for p in POLICIES]
    args.out.mkdir(parents=True, exist_ok=True)
    metadata = dict(days=args.days, per_day=args.per_day, seeds=args.seeds,
                    python=platform.python_version(), numpy=np.__version__, bootstrap=10000)
    rows, curves = [], defaultdict(list)
    pool = ProcessPoolExecutor(args.workers) if args.workers > 1 else None
    try:
        results = pool.map(experiment, tasks) if pool else map(experiment, tasks)
        for result, curve in results:
            rows.append(result)
            curves[result["mode"], result["policy"]].append(curve)
            if len(rows) % (len(MODES)*len(POLICIES)) == 0:
                print(f"{len(rows)}/{len(tasks)} runs", flush=True)
    finally:
        if pool:
            pool.shutdown()
    summary, daily, paired = summarize(rows, curves, args.seeds)
    for name, table in (("runs", rows), ("summary", summary), ("curves", daily), ("paired", paired)):
        save(args.out / (name+".csv"), table)
    (args.out/"config.json").write_text(json.dumps(metadata, indent=2)+"\n", encoding="utf-8")
    for r in summary:
        print(f"{r['mode']:10s} {r['policy']:14s} {r['ipm']:6.2f} IPM   regret {r['regret']:7.2f}")


if __name__ == "__main__":
    main()
