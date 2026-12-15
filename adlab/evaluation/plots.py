"""Build the standalone Persian comparison report from benchmark tables."""
import argparse
import csv
import json
from pathlib import Path


def load_table(path):
    def value(x):
        if not x:
            return None
        try:
            return round(float(x), 6)
        except ValueError:
            return x

    with path.open(encoding="utf-8") as file:
        return [{k: value(v) for k, v in row.items()} for row in csv.DictReader(file)]


def render(folder):
    data = {name: load_table(folder / (name + ".csv"))
            for name in ("summary", "curves", "paired")}
    data["config"] = json.loads((folder / "config.json").read_text(encoding="utf-8"))
    html = Path(__file__).with_name("compare.html").read_text(encoding="utf-8")
    payload = json.dumps(data, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    target = folder / "compare-fa.html"
    target.write_text(html.replace("/*BENCHMARK*/", payload), encoding="utf-8")
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=Path("output/phase2"))
    print(render(parser.parse_args().folder))
