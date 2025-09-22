"""Mapping from path length to screen coordinates."""
from __future__ import annotations

import math

from . import config


def path_length_to_angle(s: float, lane: int) -> float:
    """Map progress (meters) to angle accounting for lane stagger."""
    circ = config.LANE_CIRC[lane]
    offset = config.LANE_START_OFFSETS[lane]
    fraction = ((offset + s) % circ) / circ
    return fraction * 2 * math.pi


def angle_to_xy(theta: float, lane: int) -> tuple[int, int]:
    """Convert an angle to screen coordinates for the given lane."""
    a = config.TRACK_A + lane * config.LANE_GAP
    b = config.TRACK_B + lane * config.LANE_GAP
    cx, cy = config.CENTER
    x = cx + a * math.cos(theta)
    y = cy + b * math.sin(theta)
    return int(x), int(y)

