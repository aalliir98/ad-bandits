"""Reproduce the phase-one baseline with python -m adlab."""
import argparse
import csv
from dataclasses import asdict
from pathlib import Path

from .experiment import Run, UniformRandom, simulate
from .replay import write_replay
from .world import ADS


def write_csv(path, rows):
    rows = iter(rows)
    first = next(rows)
    with path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=first.keys())
        writer.writeheader()
        writer.writerow(first)
        writer.writerows(rows)


def export(run: Run, directory: Path):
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
    write_replay(run, directory / "replay-fa.html")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=14)
    parser.add_argument("--per-day", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", type=Path, default=Path("output"))
    args = parser.parse_args()
    if min(args.days, args.per_day) <= 0 or args.seed < 0:
        parser.error("Use positive days and per-day, and a nonnegative seed")
    run = simulate(UniformRandom(), days=args.days, per_day=args.per_day, seed=args.seed)
    export(run, args.out)
    n = len(run.impressions)
    clicks = sum(d.clicks for d in run.daily)
    early = sum(d.installs_received for d in run.daily[:args.days])
    total = sum(d.installs_received for d in run.daily)
    print(f"Uniform random | seed={args.seed} | {args.days} serving days")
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
