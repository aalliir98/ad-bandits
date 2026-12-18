"""Small public examples with clicks as outcomes. Never pool them with installs."""
import csv
import hashlib
import math
from pathlib import Path
from urllib.request import urlopen

import numpy as np

from .estimators import diagnostics, ratios, score

ROOT = "https://raw.githubusercontent.com/st-tech/zr-obp/8cbd5fa4558b7ad2ba4781546d6604e4cc3e07c4/obd"
FILES = {
    "random.csv": (f"{ROOT}/random/all/all.csv",
                   "7168295b6e0a9eabcf3392320a5dd434e542b68e705d5cd9491499af589812f1"),
    "bts.csv": (f"{ROOT}/bts/all/all.csv",
                "0ad874e4dbf6902f0845dd478ad8dde5ef6903583d3ffaace78411bdad064106"),
    "criteo.txt": ("https://www.cs.cornell.edu/~adith/Criteo/sample.txt",
                   "8b3e2fde7a39a1b9f5b81c0c2d44d9caff2038efa2a830c1a2edf953e7b524fa"),
}
CUTOFF = "2019-11-27"
ITEMS = 80


def prepare(folder: Path, download: bool):
    folder.mkdir(exist_ok=True, parents=True)
    for name, (url, digest) in FILES.items():
        path = folder / name
        if not path.exists() and download:
            with urlopen(url, timeout=180) as response:
                raw = response.read()
            if hashlib.sha256(raw).hexdigest() != digest:
                raise ValueError(f"Checksum mismatch for download of {name}")
            path.write_bytes(raw)
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Missing or modified sample {path}. Check the source and SHA-256.")
    return {k: dict(url=url, sha256=digest) for k, (url, digest) in FILES.items()}


def load_obd(path, training):
    with path.open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            day = row["timestamp"][:10]
            if (day < CUTOFF) != training:
                continue
            pos, item = int(row["position"]) - 1, int(row["item_id"])
            click, p = int(row["click"]), float(row["propensity_score"])
            if not (0 <= pos < 3 and 0 <= item < ITEMS and click in (0, 1) and 0 < p <= 1):
                raise ValueError("Invalid Open Bandit Dataset record")
            yield day, pos, item, click, p


def obd(folder):
    # The target mimics marginal exposure by slot. It does not replay adaptive BTS.
    exposures = np.zeros((3, ITEMS))
    clicks = np.zeros_like(exposures)
    for _, pos, item, y, _ in load_obd(folder / "bts.csv", True):
        exposures[pos, item] += 1
        clicks[pos, item] += y
    totals = exposures.sum(axis=1, keepdims=True)
    if not totals.min():
        raise ValueError("Missing position in training data")
    policy = (exposures + 1) / (totals + ITEMS)
    prior = clicks.sum(axis=1, keepdims=True) / totals
    q = (clicks + 100 * prior) / (exposures + 100)
    days, pos, actions, y, p = zip(*load_obd(folder / "random.csv", False))
    slots = np.asarray(pos)
    mu = np.full((len(y), ITEMS), 1 / ITEMS)
    for name, pi in (("Uniform", mu), ("Exposure", policy[slots])):
        result = score(actions, y, p, mu, pi, q[slots])
        intervals = result.block_intervals(days, np.random.default_rng(42))
        for method, estimate in result.estimates().items():
            low, high = intervals[method]
            yield dict(dataset="ZOZO", policy=name, method=method, n=len(y), clicks=sum(y),
                       ctr_pct=100*estimate, low_pct=100*low, high_pct=100*high,
                       **diagnostics(result.weight), expanded_n=len(y))


def parse_criteo(lines):
    lines = iter(lines)
    for header in lines:
        fields = header.split()
        if len(fields) < 7 or fields[0] != "example":
            raise ValueError("Invalid impression header")
        slots, candidates = int(fields[5]), int(fields[6])
        if not 1 <= slots <= candidates:
            raise ValueError("Invalid slate size")
        for _ in range(candidates):
            row = next(lines, "").split()
            if len(row) < 2 or row[1] != "exid:" + fields[1].rstrip(":"):
                raise ValueError("Missing or mismatched candidate")
        yield int(fields[3]), float(fields[4]), 1 / math.perm(candidates, slots)


def criteo(lines):
    y, p, pi = zip(*parse_criteo(lines))
    w = ratios(y, p, pi)
    # Only a tenth of non-clicks were retained. Estimate original traffic size.
    expansion = np.where(y, 1., 10.)
    adjusted = expansion * w
    stats = diagnostics(adjusted)
    stats["mean_weight"] = adjusted.sum() / expansion.sum()
    stats["max_weight"] = w.max()
    for method, denominator in (("IPS", expansion.sum()), ("SNIPS", adjusted.sum())):
        yield dict(dataset="Criteo", policy="UniformSlate", method=method, n=len(y),
                   clicks=sum(y), ctr_pct=100 * (adjusted @ y) / denominator,
                   low_pct=None, high_pct=None, **stats, expanded_n=int(expansion.sum()))


def evaluate_samples(folder):
    with (folder / "criteo.txt").open(encoding="utf-8") as file:
        return [*obd(folder), *criteo(file)]
