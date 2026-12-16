"""Run one ad recommendation policy and replay the resulting events."""
import argparse
import csv
from dataclasses import asdict
from pathlib import Path

from .experiment import MODES, Run, simulate
from .evaluation.benchmark import POLICIES, measure
from .replay import write_replay
from .world import ADS
from .delay.models import METHODS
from .delay.evaluation import LEARNERS


def write_csv(path, rows):
    rows = iter(rows)
    first = next(rows)
    with path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=first.keys())
        writer.writeheader()
        writer.writerow(first)
        writer.writerows(rows)


def export(run: Run, directory: Path, policy="Random", mode="delayed"):
    directory.mkdir(exist_ok=True, parents=True)
    write_csv(directory / "ads.csv", (asdict(ad) for ad in ADS))
    write_csv(directory / "impressions.csv", (
        dict(request_id=i.request_id, day=i.day, **asdict(i.context),
             ad=i.ad, propensity=i.propensity, clicked=int(i.clicked))
        for i in run.impressions
    ))
    write_csv(directory / "feedback.csv", (
        dict(request_id=f.impression.request_id, observed_day=f.observed_day,
             installed=f.installed) for f in run.feedback
    ))
    write_csv(directory / "daily.csv", (asdict(row) for row in run.daily))
    write_replay(run, directory / "replay-fa.html", policy, mode)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=14)
    parser.add_argument("--per-day", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--policy", choices=POLICIES, default="Random")
    parser.add_argument("--mode", choices=MODES, default="delayed")
    parser.add_argument("--delay-model", choices=METHODS,
                        help="Daily correction for ContextualTS or LinUCB in delayed mode")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if min(args.days, args.per_day) <= 0 or args.seed < 0:
        parser.error("Use positive days and per-day, and a nonnegative seed")
    if args.delay_model and (args.mode != "delayed" or args.policy not in LEARNERS):
        parser.error("--delay-model requires delayed mode and ContextualTS or LinUCB")
    label = args.policy
    if args.delay_model:
        policy = LEARNERS[args.policy][1](args.delay_model)
        label += "-" + args.delay_model
    else:
        policy = POLICIES[args.policy]()
    if args.out is None:
        args.out = Path("output")
        if (args.policy, args.mode) != ("Random", "delayed"):
            args.out /= f"{label}-{args.mode}"
    run = simulate(policy, days=args.days, per_day=args.per_day,
                   seed=args.seed, mode=args.mode)
    export(run, args.out, label, args.mode)
    metrics, curve = measure(run, args.days)
    write_csv(args.out / "learning.csv", curve)
    n = len(run.impressions)
    clicks = sum(d.clicks for d in run.daily)
    early = sum(d.installs_received for d in run.daily[:args.days])
    total = sum(d.installs_received for d in run.daily)
    print(f"{label} | {args.mode} | seed={args.seed} | {args.days} serving days")
    print(f"Expected regret: {metrics['regret']:.2f} | optimal choices: {metrics['best_pct']:.2f}%")
    print(f"Impressions: {n:,} | clicks: {clicks:,} | CTR: {clicks / n:.2%}")
    print(f"Installs known at end of day {args.days}: {early}")
    print(f"Pending at that point: {run.daily[args.days - 1].pending}")
    print(f"Final installs: {total} | per 1,000 impressions: {1000 * total / n:.2f}")
    example = next((f for f in run.feedback
                    if f.installed and f.observed_day - f.impression.day >= 2), None)
    if example:
        x = example.impression
        print(f"Example #{x.request_id}: {x.context}, ad={x.ad}, clicked on day {x.day}, "
              f"install observed on day {example.observed_day}")
    print("CSV files and replay-fa.html:", args.out.resolve())


if __name__ == "__main__":
    main()
