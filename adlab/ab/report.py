"""Refresh the standalone report using saved aggregates only."""
import argparse
import csv
import json
from pathlib import Path


def render(folder):
    data = {"config": json.loads((folder / "config.json").read_text(encoding="utf-8"))}
    tables = ["daily", "summary"]
    if data["config"].get("aa_batches"):
        tables.append("aa_check")
    for key in tables:
        with (folder / f"{key}.csv").open(encoding="utf-8", newline="") as file:
            data[key] = [{k: v if k in ("arm", "test", "metric", "batch") else float(v) if v else None
                          for k, v in row.items()} for row in csv.DictReader(file)]
    template = Path(__file__).with_name("report.html").read_text(encoding="utf-8")
    payload = json.dumps(data, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    target = folder / "compare-fa.html"
    target.write_text(template.replace("__DATA__", payload), encoding="utf-8")
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=Path("output/phase5"))
    print(render(parser.parse_args().folder))
