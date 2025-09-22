"""Rendering helpers for the race visualization."""
from __future__ import annotations

import time

import pygame

from . import config, geometry
from .model import Horse


def draw_track(screen: pygame.Surface) -> None:
    # base lanes
    for lane in range(config.N_HORSES):
        a = config.TRACK_A + lane * config.LANE_GAP
        b = config.TRACK_B + lane * config.LANE_GAP
        rect = pygame.Rect(0, 0, 2 * a, 2 * b)
        rect.center = config.CENTER
        pygame.draw.ellipse(screen, (80, 80, 80), rect, width=1)
    # start/finish line
    sx, sy = geometry.angle_to_xy(0, 0)
    pygame.draw.line(screen, (240, 240, 240), (sx - 12, sy), (sx + 12, sy), 2)


def draw_horses(screen: pygame.Surface, field: list[Horse]) -> None:
    for h in field:
        theta = geometry.path_length_to_angle(h.s, h.lane)
        x, y = geometry.angle_to_xy(theta, h.lane)
        pygame.draw.circle(screen, h.color, (x, y), 5)


def draw_ui(
    screen: pygame.Surface,
    field: list[Horse],
    start_time: float | None,
    finished: bool,
    distance_m: float,
    final_time: float | None,
) -> None:
    font = pygame.font.SysFont("consolas", 18)
    small = pygame.font.SysFont("consolas", 14)

    # Leaderboard keeps finished horses locked by rank, others by distance covered
    def leaderboard_key(h: Horse):
        if h.rank is not None:
            return (0, h.rank)
        return (1, -h.s)

    order = sorted(field, key=leaderboard_key)

    # Panel background
    panel = pygame.Rect(config.WIDTH - 260, 0, 260, config.HEIGHT)
    pygame.draw.rect(screen, (18, 18, 18), panel)

    # Header
    title = font.render("LIVE RACE", True, (230, 230, 230))
    screen.blit(title, (config.WIDTH - 245, 12))

    # Clock freezes once the last horse finishes
    if finished and final_time is not None:
        t = final_time
    else:
        now = time.time()
        t = 0.0 if start_time is None else max(0.0, now - start_time)
    clk = font.render(f"t = {t:5.1f}s", True, (200, 200, 200))
    screen.blit(clk, (config.WIDTH - 245, 40))

    # Progress + standings
    y = 70
    for i, h in enumerate(order[:14], start=1):
        frac = min(1.0, h.s / distance_m)
        bar_w = 160
        # bar bg
        pygame.draw.rect(screen, (40, 40, 40), (config.WIDTH - 245, y + 12, bar_w, 6))
        # bar fill
        pygame.draw.rect(screen, h.color, (config.WIDTH - 245, y + 12, int(bar_w * frac), 6))
        name = f"{i:2d}. {h.name[:12]:12s}"
        txt = small.render(name, True, (220, 220, 220))
        screen.blit(txt, (config.WIDTH - 245, y))
        y += 26

    msg1 = small.render("SPACE start/pause | R reset", True, (180, 180, 180))
    msg2 = small.render("| S screenshot | Q/ESC quit", True, (180, 180, 180))

    screen.blit(msg1, (config.WIDTH - 252, config.HEIGHT - 42))
    screen.blit(msg2, (config.WIDTH - 252, config.HEIGHT - 26))

    if finished:
        fin = font.render("FINISHED", True, (240, 220, 40))
        screen.blit(fin, (config.WIDTH - 245, config.HEIGHT - 56))
