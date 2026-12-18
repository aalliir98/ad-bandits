"""Shared adapters for a fresh simulation and the saved benchmark tables."""
import csv
import json
from pathlib import Path

from ..delay.evaluation import LEARNERS
from ..delay.models import METHODS
from ..evaluation.benchmark import POLICIES, measure
from ..experiment import MODES, simulate
from ..policies import EpsilonGreedy
from ..world import WINDOW

REPORTS = Path(__file__).resolve().parents[2] / "reports"
NAMES = ("ContextualTS", "LinUCB", "Thompson", "EpsilonGreedy", "UCB1",
         "Greedy", "Random", "Oracle")
DEFAULT = dict(days=14, per_day=1000, seed=42, mode="delayed", correction="wait",
               epsilon=.10, alpha=.2, scale=.1, policies=["ContextualTS", "LinUCB",
                                                          "Thompson", "Random"])
LIMITS = dict(days=(1, 30), per_day=(10, 3000), seed=(0, 999999),
              epsilon=(0, 1), alpha=(0, 5), scale=(.001, 2))
MAX_WORK = 180000


def validate(config):
    if not isinstance(config, dict) or config.keys() != DEFAULT.keys():
        raise ValueError("Invalid settings")
    for key, (low, high) in LIMITS.items():
        value = config[key]
        allowed = (int,) if key in ("seed", "days", "per_day") else (float, int)
        if type(value) not in allowed or not low <= value <= high:
            raise ValueError(f"{key} must be between {low} and {high}")
    names = config["policies"]
    if (not isinstance(names, list) or not 1 <= len(names) <= len(NAMES)
            or any(name not in NAMES for name in names) or len(set(names)) != len(names)):
        raise ValueError("Choose distinct supported policies")
    if config["days"] * config["per_day"] * len(names) > MAX_WORK:
        raise ValueError("Simulation exceeds the work limit")
    if config["mode"] not in MODES or config["correction"] not in ("wait", *METHODS):
        raise ValueError("Invalid feedback option")
    if config["correction"] != "wait" and (config["mode"] != "delayed"
                                          or not any(p in LEARNERS for p in names)):
        raise ValueError("Correction requires delayed feedback and a contextual learner")


def make_policy(name, config):
    if name == "EpsilonGreedy":
        return EpsilonGreedy(config["epsilon"])
    if name in LEARNERS:
        args = {"alpha": config["alpha"]} if name == "LinUCB" else {"scale": config["scale"]}
        standard, delayed = LEARNERS[name]
        method = config["correction"]
        return standard(**args) if method == "wait" else delayed(method, **args)
    return POLICIES[name]()


def compare(config):
    validate(config)
    results = []
    for name in config["policies"]:
        run = simulate(make_policy(name, config), days=config["days"], per_day=config["per_day"],
                       mode=config["mode"], seed=config["seed"])
        final, curve = measure(run, config["days"])
        # Keep the as-of counts separate from outcomes attributed back to serving days.
        known = 0
        history = []
        for day in run.daily:
            known += day.installs_received
            history.append(dict(day=day.day, known=known, pending=day.pending))
        results.append(dict(policy=name, final=final, curve=curve, history=history))
    return dict(config=config, results=results)


def number(value):
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        return value


def table(phase, file, columns=None):
    with (REPORTS / f"phase{phase}" / f"{file}.csv").open(encoding="utf-8-sig",
                                                            newline="") as stream:
        return [{k: number(row[k]) for k in (columns or row)} for row in csv.DictReader(stream)]


def archive():
    metrics = ["policy", "mode", "ipm", "ctr_pct", "regret", "best_pct", "ipm_lo", "ipm_hi"]
    configs = {str(i): json.loads((REPORTS / f"phase{i}" / "config.json").read_text(
        encoding="utf-8")) for i in range(2, 6)}
    return dict(configs=configs, policies=table(2, "summary", metrics),
                delay=table(3, "summary"), pairs=table(3, "paired"),
                ope=table(4, "summary"), clicks=table(4, "clicks"),
                ab=table(5, "summary"), daily=table(5, "daily"), audit=table(5, "aa_check"))


def examples():
    # Include every selectable policy in each portable scenario.
    for changes in ({}, dict(mode="immediate"), dict(mode="same_day"),
                    dict(correction="joint"), dict(days=7, per_day=300, seed=7)):
        yield compare({**DEFAULT, **changes, "policies": list(NAMES)})


def bundle(live=False):
    return dict(defaults=DEFAULT, names=NAMES, limits=LIMITS, maxWork=MAX_WORK, window=WINDOW,
                archive=archive(), scenarios=[compare(DEFAULT)] if live else list(examples()))
