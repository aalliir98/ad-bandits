"""Refresh the offline report from the saved, auditable CSV files."""
import argparse
import json
from collections import defaultdict
from pathlib import Path

from ..evaluation.plots import load_table


def render(folder):
    payload = {name: load_table(folder / (name + ".csv"))
               for name in ("summary", "paired", "curves", "risk", "delay", "calibration")}
    payload["config"] = json.loads((folder / "config.json").read_text(encoding="utf-8"))
    example = folder / "walkthrough.csv"
    payload["walkthrough"] = load_table(example) if example.is_file() else []
    # Keep individual seed traces in CSV, embed only their means in the chart.
    traces = defaultdict(list)
    for row in payload.pop("curves"):
        traces[row["policy"], row["method"], row["day"]].append(row["ipm"])
    payload["curves"] = [dict(policy=p, method=m, day=d, ipm=sum(x)/len(x))
                         for (p, m, d), x in traces.items()]
    template = Path(__file__).with_name("report.html").read_text(encoding="utf-8")
    data = json.dumps(payload, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    target = folder / "compare-fa.html"
    target.write_text(template.replace("/*DATA*/", data), encoding="utf-8")
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=Path("output/phase3"))
    print(render(parser.parse_args().folder))
