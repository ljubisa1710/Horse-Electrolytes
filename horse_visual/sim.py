"""Race physics integration."""
from __future__ import annotations

import random

from .model import Horse


def step(h: Horse, dt: float, remaining: float, rng: random.Random) -> None:
    """Advance horse state by one timestep."""
    # Phases: break (0..100m) -> cruise (..stamina) -> fatigue -> burst (last 300m)
    if h.s < 100:
        v = h.base_v * 1.02
    elif h.s < h.stamina:
        v = h.base_v
    else:
        overshoot = h.s - h.stamina
        v = max(0.0, h.base_v * (1.0 - 0.0008 * overshoot))

    if remaining < 300:
        v *= (1.0 + 0.06 * h.burst)

    # noise
    v = max(0.01, v + rng.gauss(0, h.variance))

    h.s += v * dt

