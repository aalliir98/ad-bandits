"""Refresh the standalone report from phase-four tables."""
import argparse
import csv
import json
from pathlib import Path


def render(folder):
    config = json.loads((folder / "config.json").read_text(encoding="utf-8"))
    data = {"config": config, "clicks": []}
    for key in ["summary", "example"] + (["clicks"] if config["sources"] else []):
        with (folder / f"{key}.csv").open(encoding="utf-8", newline="") as file:
            data[key] = list(csv.DictReader(file))
    template = Path(__file__).with_name("report.html").read_text(encoding="utf-8")
    payload = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    (folder / "compare-fa.html").write_text(template.replace("__DATA__", payload),
                                             encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=Path("output/phase4"))
    render(parser.parse_args().folder)
