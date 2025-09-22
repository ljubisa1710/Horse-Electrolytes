"""Global configuration and track geometry constants."""
from __future__ import annotations

import math

# Window / display settings
WIDTH, HEIGHT = 1200, 640
FPS = 5

# Track shape parameters
TRACK_A = 300   # horizontal radius of the ellipse
TRACK_B = 200   # vertical radius
LANE_GAP = 8
N_HORSES = 8
CENTER = (WIDTH // 2 - 80, HEIGHT // 2)

# Default race setup
LAPS = 1.0              # default number of laps if no explicit distance is provided
RACE_DISTANCE_M = None  # set to a float (meters) to override laps-based distance
DT_SIM = 1.0 / FPS  # seconds per tick in the integrator


def ellipse_circumference(a: float, b: float) -> float:
    """Ramanujan II approximation for ellipse circumference."""
    h = ((a - b) ** 2) / ((a + b) ** 2)
    return math.pi * (a + b) * (1 + (3 * h) / (10 + math.sqrt(4 - 3 * h)))


BASE_CIRC = ellipse_circumference(TRACK_A, TRACK_B)


def resolve_race_distance(base_circ: float) -> float:
    """Return the target race distance in meters."""
    if RACE_DISTANCE_M is not None:
        return float(RACE_DISTANCE_M)
    return float(base_circ * LAPS)


DEFAULT_DISTANCE_M = resolve_race_distance(BASE_CIRC)

# Precompute per-lane circumferences; offsets depend on race distance.
LANE_CIRC = [
    ellipse_circumference(TRACK_A + lane * LANE_GAP, TRACK_B + lane * LANE_GAP)
    for lane in range(N_HORSES)
]


def compute_lane_offsets(distance_m: float) -> list[float]:
    """Return stagger offsets so each lane covers exactly distance_m meters."""
    return [
        (circ - (distance_m % circ)) % circ
        for circ in LANE_CIRC
    ]


LANE_START_OFFSETS = compute_lane_offsets(DEFAULT_DISTANCE_M)


def set_lane_offsets(distance_m: float) -> None:
    """Update lane start offsets for a new race distance."""
    global LANE_START_OFFSETS
    LANE_START_OFFSETS = compute_lane_offsets(distance_m)
