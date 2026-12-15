"""Run a daily decision loop. All updates happen at the end of the day."""
from collections import defaultdict
from dataclasses import dataclass
from typing import Protocol

import numpy as np

from .world import ADS, WINDOW, Ad, Context, outcome, traffic


@dataclass(frozen=True)
class Impression:
    request_id: int
    day: int
    context: Context
    ad: str
    propensity: float
    clicked: bool


@dataclass(frozen=True)
class Feedback:
    impression: Impression
    observed_day: int
    installed: int


@dataclass(frozen=True)
class Daily:
    day: int
    impressions: int
    clicks: int
    installs_received: int
    negatives_received: int
    pending: int


@dataclass
class Run:
    impressions: list[Impression]
    feedback: list[Feedback]
    daily: list[Daily]


class Policy(Protocol):
    def distribution(self, context: Context, ads: tuple[Ad, ...]) -> list[float]:
        """Probability of selecting each ad given what is known now."""
        ...

    def observe(self, feedback: Feedback) -> None: ...


class UniformRandom:
    def distribution(self, context, ads):
        return [1 / len(ads)] * len(ads)

    def observe(self, feedback):
        pass  # The baseline never learns.


def simulate(policy: Policy, *, days=14, per_day=1000, seed=42) -> Run:
    if days < 1 or per_day < 1:
        raise ValueError("days and per_day must be positive")
    world_seed, choice_seed = np.random.SeedSequence(seed).spawn(2)
    world_rng = np.random.default_rng(world_seed)
    choice_rng = np.random.default_rng(choice_seed)
    queue = defaultdict(list)
    run = Run([], [], [])

    # 1. Generate requests only during the serving period.
    # 2. Continue processing feedback after serving stops.
    for day in range(1, days + WINDOW + 1):
        n = per_day if day <= days else 0
        clicks = 0
        for context, draw in traffic(world_rng, n):
            weights = policy.distribution(context, ADS)
            index = choice_rng.choice(len(ADS), p=weights)
            ad = ADS[index]
            clicked, reward, delay = outcome(context, ad, draw)
            impression = Impression(len(run.impressions) + 1, day, context,
                                    ad.name, float(weights[index]), clicked)
            run.impressions.append(impression)
            clicks += int(clicked)
            queue[day + delay].append(Feedback(impression, day + delay, reward))

        # A policy sees exactly one final label per shown ad, only when due.
        arrived = queue.pop(day, [])
        for event in arrived:
            policy.observe(event)
        run.feedback.extend(arrived)
        positives = sum(event.installed for event in arrived)
        run.daily.append(Daily(day, n, clicks, positives, len(arrived) - positives,
                               len(run.impressions) - len(run.feedback)))
    return run
