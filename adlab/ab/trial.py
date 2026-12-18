"""Run two isolated learners on disjoint random halves of each day's traffic."""
from functools import partial

import numpy as np

from ..delay.evaluation import LEARNERS
from ..delay.models import METHODS
from ..evaluation.benchmark import POLICIES
from ..experiment import simulate
from ..world import WINDOW

FACTORIES = {name: factory for name, factory in POLICIES.items() if name != "Oracle"}
for name, (_, delayed) in LEARNERS.items():
    for method in METHODS:
        FACTORIES[f"{name}-{method}"] = partial(delayed, method)


class SplitTrial:
    """Adapter for simulate(). Assignment is fixed before any outcomes arrive."""

    def __init__(self, a, b, days, per_day, seed):
        if a is b:
            raise ValueError("Learners must have separate state")
        if days < 1 or per_day < 2 or per_day % 2:
            raise ValueError("Need positive days and an even, positive daily traffic count")
        self.learners = (a, b)
        # simulate uses child streams 0 and 1 for the world and policy draws.
        split, left, right = np.random.SeedSequence(seed).spawn(5)[2:]
        self.rngs = (np.random.default_rng(left), np.random.default_rng(right))
        rng = np.random.default_rng(split)
        block = np.repeat([0, 1], per_day // 2)
        self.assignment = np.concatenate([rng.permutation(block) for _ in range(days)])
        self.cursor = 0
        self.curve = []
        self.totals = np.zeros((2, 4), dtype=int)

    def sample(self, context, ads, rng):
        arm = self.assignment[self.cursor]
        self.cursor += 1
        learner, choices = self.learners[arm], self.rngs[arm]
        if hasattr(learner, "sample"):
            return learner.sample(context, ads, choices)
        return int(choices.choice(len(ads), p=learner.distribution(context, ads)))

    def observe_day(self, day, impressions, feedback):
        shown, arrived = ([], []), ([], [])
        for i in impressions:
            shown[self.assignment[i.request_id - 1]].append(i)
        for f in feedback:
            arrived[self.assignment[f.impression.request_id - 1]].append(f)
        for k, learner in enumerate(self.learners):
            views, events = shown[k], arrived[k]
            if hasattr(learner, "observe_day"):
                learner.observe_day(day, views, events)
            else:
                for f in events:
                    learner.observe(f)
            self.totals[k] += [len(views), sum(i.clicked for i in views),
                               sum(f.installed for f in events), len(events)]
            n, clicks, known, resolved = map(int, self.totals[k])
            self.curve.append(dict(day=day, arm="AB"[k], n=n, clicks=clicks,
                                   installs=known, pending=n-resolved,
                                   ipm=1000*known/n, ctr_pct=100*clicks/n))


def trial(seed, days, per_day, control, variant):
    split = SplitTrial(FACTORIES[control](), FACTORIES[variant](), days, per_day, seed)
    run = simulate(split, days=days, per_day=per_day, seed=seed)
    if (split.cursor != len(split.assignment) or run.daily[-1].pending
            or len(split.curve) != 2 * (days + WINDOW)):
        raise RuntimeError("Incomplete A/B follow-up")
    rows = []
    for k, policy in enumerate((control, variant)):
        stop = split.curve[2*(days-1) + k]
        final = split.curve[-2+k]
        if final["pending"] or final["n"] != days * per_day // 2:
            raise RuntimeError("Incomplete or imbalanced arm")
        rows.append(dict(seed=seed, policy=policy, **final, stop_ipm=stop["ipm"],
                         pending_at_stop=stop["pending"], installs_at_stop=stop["installs"],
                         late_installs=final["installs"]-stop["installs"]))
    return rows, split.curve


def experiment(task):
    seed, days, per_day, control, variant = task
    result = []
    for test, other in (("AB", variant), ("AA", control)):
        # Fresh policies in each trial. Keep the traffic and split matched for A/A.
        rows, curve = trial(seed, days, per_day, control, other)
        result.append(([dict(test=test, **r) for r in rows],
                       [dict(test=test, seed=seed, **r) for r in curve]))
    return result
