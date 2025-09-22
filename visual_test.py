#!/usr/bin/env python3
"""
Horse Racing – Live Visual (pygame)
-----------------------------------
Minimal real-time visualization: horses are colored dots running on an
oval loop. Intended as a lightweight testbed before wiring into the
full betting/pari-mutuel CLI.

Controls
- SPACE: start race (or pause/resume mid-race)
- R: reset with a fresh field (same seed unless changed)
- S: screenshot to ./screenshot.png
- ESC / Q: quit

Requirements
  pip install pygame

Run
  python visual_test.py [seed] [--distance METERS | --laps LAPS]

Notes
- Physics is intentionally simple but pluggable. Each horse has base
  speed, stamina threshold, variance, late burst. Ground/going omitted
  to keep it lean; add later if desired.
- Leaderboard updates live; race finishes when the leader covers the
  configured race distance (others continue until they finish to record times).
- Timers, splits, and finish order are printed and shown in-UI.
"""
from __future__ import annotations

import argparse
import random
import time

import pygame

from horse_visual import config, sim, ui
from horse_visual.model import Horse, make_field


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Horse racing visual test harness")
    parser.add_argument("seed", nargs="?", type=int, help="RNG seed for reproducible fields")
    parser.add_argument("--distance", type=float, help="Override race distance in meters")
    parser.add_argument("--laps", type=float, help="Override number of laps (can be fractional)")
    args = parser.parse_args()

    if args.distance is not None and args.laps is not None:
        parser.error("Specify either --distance or --laps, not both")
    if args.distance is not None and args.distance <= 0:
        parser.error("--distance must be positive")
    if args.laps is not None and args.laps <= 0:
        parser.error("--laps must be positive")
    return args


def apply_distance_override(distance_arg: float | None, laps_arg: float | None) -> float:
    if distance_arg is not None:
        return float(distance_arg)
    if laps_arg is not None:
        return float(config.BASE_CIRC * laps_arg)
    return float(config.DEFAULT_DISTANCE_M)


def main() -> None:
    args = parse_args()

    seed = args.seed
    distance_m = apply_distance_override(args.distance, args.laps)
    config.set_lane_offsets(distance_m)

    rng = random.Random(seed)

    pygame.init()
    screen = pygame.display.set_mode((config.WIDTH, config.HEIGHT))
    pygame.display.set_caption("Horse Racing – Live Visual (pygame)")
    clock = pygame.time.Clock()

    def reset_field() -> list[Horse]:
        field = make_field(rng, config.N_HORSES)
        for i, h in enumerate(field):
            h.lane = i  # fixed lane order
            h.s = 0.0
            h.t_fin = None
            h.rank = None
        return field

    field = reset_field()
    running = True
    playing = False
    finished = False
    start_time: float | None = None
    final_time: float | None = None

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_ESCAPE, pygame.K_q):
                    running = False
                elif event.key == pygame.K_SPACE:
                    if not playing:
                        playing = True
                        if start_time is None:
                            start_time = time.time()
                    else:
                        playing = False
                elif event.key == pygame.K_r:
                    field = reset_field()
                    playing = False
                    finished = False
                    start_time = None
                    final_time = None
                elif event.key == pygame.K_s:
                    pygame.image.save(screen, "screenshot.png")
                    print("Saved screenshot.png")

        if playing and not finished:
            for h in field:
                if h.t_fin is not None:
                    continue
                remaining = max(0.0, distance_m - h.s)
                sim.step(h, config.DT_SIM, remaining, rng)
                if h.s >= distance_m and h.t_fin is None:
                    h.s = distance_m
                    finish_time = 0.0 if start_time is None else (time.time() - start_time)
                    h.t_fin = finish_time
                    h.rank = sum(1 for _ in field if _.t_fin is not None)
                    final_time = finish_time if final_time is None else max(final_time, finish_time)

            finished = all(h.t_fin is not None for h in field)
            if finished:
                playing = False

        screen.fill((12, 12, 12))
        ui.draw_track(screen)
        ui.draw_horses(screen, field)
        ui.draw_ui(screen, field, start_time, finished, distance_m, final_time)

        pygame.display.flip()
        clock.tick(config.FPS)

    if any(h.t_fin is not None for h in field):
        print("\n=== RESULTS ===")
        order = sorted(field, key=lambda horse: (horse.t_fin if horse.t_fin is not None else 1e9))
        for i, h in enumerate(order, start=1):
            print(f"{i:2d}. {h.name:12s}  {h.t_fin:5.2f}s")

    pygame.quit()


if __name__ == "__main__":
    main()

