"""Horse roster utilities and data model."""
from __future__ import annotations

import random
from dataclasses import dataclass

from . import config


@dataclass
class Horse:
    name: str
    color: tuple[int, int, int]
    lane: int
    base_v: float      # m/s (visual units)
    stamina: float     # meters
    burst: float       # 0..1 multiplier factor for final 300m
    variance: float    # per-tick gaussian noise scale

    # live state
    s: float = 0.0     # distance covered (meters along path)
    t_fin: float | None = None
    rank: int | None = None


NAMES = [
    "Thunder", "Comet", "Mirage", "Foxglove", "Anthem", "Whisper",
    "Sable", "Crimson", "Ember", "Lucky", "Prairie", "Beacon",
    "Rocket", "Harbor", "Neon", "Orbit",
]


COLORS = [
    (231, 76, 60), (52, 152, 219), (46, 204, 113), (155, 89, 182), (241, 196, 15),
    (230, 126, 34), (26, 188, 156), (149, 165, 166)
]


def make_field(rng: random.Random, n: int = config.N_HORSES) -> list[Horse]:
    """Generate a randomized field of horses."""
    field: list[Horse] = []
    for i in range(n):
        name = rng.choice(NAMES) + f" #{rng.randint(1, 99)}"
        color = COLORS[i % len(COLORS)]
        lane = i
        base_v = rng.uniform(15.2, 17.8)      # m/s
        stamina = rng.uniform(750, 1100)      # meters
        burst = rng.uniform(0.4, 1.0)         # fraction for late kick
        variance = rng.uniform(0.03, 0.18)
        field.append(Horse(name, color, lane, base_v, stamina, burst, variance))
    return field

