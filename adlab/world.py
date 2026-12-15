"""Hidden simulator mechanics. A policy only receives Context and Ad objects."""
from dataclasses import dataclass
from math import exp

import numpy as np


@dataclass(frozen=True)
class Context:
    interest: str
    device: str
    hour: int


@dataclass(frozen=True)
class Ad:
    name: str
    category: str
    preferred_device: str


ADS = (
    Ad("A", "games", "android"), Ad("B", "games", "ios"),
    Ad("C", "shopping", "android"), Ad("D", "shopping", "ios"),
    Ad("E", "education", "android"), Ad("F", "education", "ios"),
)
INTERESTS = ("games", "shopping", "education")
WINDOW = 7  # Day offsets 0 through 7, inclusive.

# Synthetic probabilities, conditional on an installation within the window.
# Fast and slow campaigns can both produce early and late events.
DELAYS = {
    "games":     (.44, .23, .12, .08, .05, .04, .02, .02),
    "shopping":  (.23, .21, .16, .12, .10, .08, .06, .04),
    "education": (.10, .12, .14, .16, .15, .13, .11, .09),
}


def sigmoid(x: float) -> float:
    return 1 / (1 + exp(-x))


def probabilities(user: Context, ad: Ad) -> tuple[float, float]:
    """Return P(click) and P(install by day 7 | click), never policy inputs."""
    match = user.interest == ad.category
    device_fit = user.device == ad.preferred_device
    evening = 18 <= user.hour <= 23
    click = sigmoid(-3.8 + 1.3 * match + .4 * device_fit + .3 * evening)
    install_given_click = sigmoid(-2.8 + 1.1 * match + .6 * device_fit)
    return click, install_given_click


@dataclass(frozen=True)
class Draw:
    """Private random numbers for one request, independent of which ad wins."""
    click: float
    install: float
    delay: float


def traffic(rng: np.random.Generator, size: int):
    interests = rng.choice(len(INTERESTS), size=size, p=[.4, .35, .25])
    devices = rng.random(size) < .7
    hours = rng.integers(0, 24, size=size)
    draws = rng.random((size, 3))
    for i in range(size):
        context = Context(INTERESTS[interests[i]], "android" if devices[i] else "ios",
                          int(hours[i]))
        yield context, Draw(*draws[i])


def outcome(user: Context, ad: Ad, draw: Draw) -> tuple[bool, int, int]:
    """Return click, eventual installation label, and days until label is known."""
    p_click, p_install = probabilities(user, ad)
    if draw.click >= p_click:
        return False, 0, 0  # In this model, installation requires a click.
    if draw.install >= p_install:
        return True, 0, WINDOW  # Still pending until the window closes.
    cdf = np.cumsum(DELAYS[ad.category])
    delay = min(WINDOW, int(np.searchsorted(cdf, draw.delay, side="right")))
    return True, 1, delay
