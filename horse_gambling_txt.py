#!/usr/bin/env python3
"""
Horse Racing & Betting Game (CLI)
---------------------------------
A solo-friendly, replayable text game that simulates horse races and
pari‑mutuel betting (WIN bets) with AI bettors building the pools.

Features
- Procedural horses with distinct stats (break speed, cruising speed,
  stamina, burst, variance, track preference).
- Track conditions (Firm/Good/Soft/Heavy) and distance affect outcomes.
- Multi‑race cards (5 races by default) with 6–10 runners each.
- Pari‑mutuel pools with house takeout, live odds before the off.
- Player bankroll, multiple tickets per race, ROI tracking, simple save/load.
- Deterministic seeds for reproducible race days.

Future extensions (hooks included in code comments):
- Place/Show, Exacta/Trifecta pools
- Jockey/Trainer form; Horse “form” from past runs
- Career mode across weeks with evolving ratings

Run:
  python horse_betting_game.py

"""
from __future__ import annotations

import json
import math
import os
import random
import sys
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Tuple, Optional

# ============================
# Utility helpers
# ============================

def frac_odds(decimal_odds: float) -> str:
    """Convert decimal odds to a fractional string like 5/2.
    Avoid super tiny denominators; round to nearest 1/10.
    """
    if decimal_odds <= 1.0:
        return "1/100"
    frac = decimal_odds - 1.0
    # Rational approximation with small denominator
    denom = 10
    num = int(round(frac * denom))
    # Reduce fraction
    def gcd(a, b):
        while b:
            a, b = b, a % b
        return a
    g = gcd(max(num,1), denom)
    num //= g
    denom //= g
    return f"{num}/{denom}"

# ============================
# Domain Models
# ============================

TRACK_CONDITIONS = ["Firm", "Good", "Soft", "Heavy"]
TRACK_EFFECT = {  # multiplier applied to horse effective speed depending on pref
    "Firm": 1.00,
    "Good": 0.99,
    "Soft": 0.975,
    "Heavy": 0.96,
}

@dataclass
class Horse:
    name: str
    break_speed: float     # early acceleration / gate speed
    cruise_speed: float    # mid-race sustainable speed
    stamina: float         # how long before fatigue ramps up
    burst: float           # late kick potential
    variance: float        # randomness scale per second
    ground_pref: str       # preferred going
    rating: float = 75.0   # overall class; moves in career mode
    history: List[Dict] = field(default_factory=list)  # past performances

    def to_public_line(self) -> str:
        return (f"{self.name:14s} (cls {self.rating:.0f}) pref {self.ground_pref[:1]}\n"
                f"  BRK {self.break_speed:.1f}  CRU {self.cruise_speed:.1f}  STA {self.stamina:.1f}  BUR {self.burst:.1f}  VAR {self.variance:.2f}")

@dataclass
class Race:
    number: int
    distance_m: int
    going: str
    horses: List[Horse]
    seed: int

    def simulate(self) -> Tuple[List[Tuple[Horse, float]], Dict[str, float]]:
        """Simulate the race. Returns (results, sectionals)
        results: list of (horse, finish_time_seconds) sorted asc.
        sectionals: mapping horse_name -> last 200m split (for flavor)
        """
        rng = random.Random(self.seed)
        dt = 0.2  # seconds per tick
        total_time = 0.0
        # Distances covered per horse
        covered = {h.name: 0.0 for h in self.horses}
        fat = {h.name: 0.0 for h in self.horses}  # fatigue accumulation
        last_200m_start = max(self.distance_m - 200, 0)
        last_200m_time = {h.name: 0.0 for h in self.horses}
        passed_last_200m = {h.name: False for h in self.horses}

        # Per-horse finish times
        finished: Dict[str, float] = {}

        # Precompute ground effects: prefered going gives small boost, disliked gives penalty
        def ground_mult(h: Horse) -> float:
            base = TRACK_EFFECT.get(self.going, 1.0)
            # preference: +1.5% if matches, -1% if opposite end
            pref = 1.0
            if h.ground_pref == self.going:
                pref += 0.015
            else:
                # crude: Firm vs Heavy are opposites; Good/Soft are middle
                if (h.ground_pref, self.going) in [("Firm","Heavy"),("Heavy","Firm")]:
                    pref -= 0.01
            return base * pref

        ground_cache = {h.name: ground_mult(h) for h in self.horses}

        while len(finished) < len(self.horses):
            total_time += dt
            for h in self.horses:
                if h.name in finished:
                    continue
                dist = covered[h.name]

                # Phase-based effective speed model (m/s)
                # Gate/break (first 100m): break_speed influences
                if dist < 100:
                    base_v = h.break_speed
                # Cruise up to stamina threshold
                elif dist < h.stamina:
                    base_v = h.cruise_speed
                else:
                    # After stamina: cruise with fatigue penalty
                    overshoot = dist - h.stamina
                    penalty = 0.0008 * overshoot  # grows with distance over stamina
                    base_v = max(0.0, h.cruise_speed * (1.0 - penalty))

                # Late burst in final 300m, scaled by remaining stamina
                if dist > self.distance_m - 300:
                    burst_factor = (h.burst / 100.0)
                    base_v *= (1.0 + 0.05 * burst_factor)

                # Ground & variance
                v = base_v * ground_cache[h.name]
                noise = rng.gauss(0, h.variance)
                v = max(0.01, v + noise)

                # Update distances
                covered[h.name] += v * dt

                # Track last 200m split times
                if not passed_last_200m[h.name] and covered[h.name] >= last_200m_start:
                    passed_last_200m[h.name] = True
                    last_200m_time[h.name] = 0.0
                if passed_last_200m[h.name] and h.name not in finished:
                    last_200m_time[h.name] += dt

                # Check finish
                if covered[h.name] >= self.distance_m:
                    finished[h.name] = total_time

            # safety break (shouldn't trigger)
            if total_time > 1000:
                raise RuntimeError("Simulation runaway")

        # Sort results by time; simple photo-finish tie-breaker with tiny jitter
        order = sorted(((h, finished[h.name]) for h in self.horses), key=lambda x: (x[1], rng.random()*1e-6))
        # Prepare sectionals (use last_200m_time; may be slight under/over due to dt discretization)
        sectionals = {name: last_200m_time[name] for name in last_200m_time}
        return order, sectionals

@dataclass
class Ticket:
    kind: str  # 'WIN' (hooks for 'PLACE','SHOW','EXACTA', etc.)
    race_no: int
    horse_name: str
    stake: int

@dataclass
class Bettor:
    name: str
    bankroll: int
    is_player: bool = False

# ============================
# Pari‑mutuel engine
# ============================

@dataclass
class Tote:
    takeout: float = 0.15  # 15% house take
    pools: Dict[str, Dict[int, Dict[str, int]]] = field(default_factory=lambda: {"WIN": {}})

    def add_bet(self, race_no: int, kind: str, horse_name: str, stake: int):
        race_pool = self.pools.setdefault(kind, {}).setdefault(race_no, {})
        race_pool[horse_name] = race_pool.get(horse_name, 0) + stake

    def pool_total(self, race_no: int, kind: str) -> int:
        return sum(self.pools.get(kind, {}).get(race_no, {}).values())

    def horse_bet(self, race_no: int, kind: str, horse_name: str) -> int:
        return self.pools.get(kind, {}).get(race_no, {}).get(horse_name, 0)

    def live_decimal_odds(self, race_no: int, horse_name: str) -> float:
        pool = self.pool_total(race_no, "WIN")
        on_horse = max(1, self.horse_bet(race_no, "WIN", horse_name))
        if pool == 0:
            return 1.0
        return max(1.01, ((pool * (1 - self.takeout)) / on_horse))

    def payout(self, race_no: int, kind: str, winner: str, stake: int) -> int:
        assert kind == "WIN", "Only WIN implemented"
        pool = self.pool_total(race_no, kind)
        on_winner = max(1, self.horse_bet(race_no, kind, winner))
        if on_winner <= 0:
            return 0
        dividend = (pool * (1 - self.takeout)) / on_winner
        return int(round(stake * dividend))

# ============================
# Game orchestration
# ============================

HORSE_NAMES = [
    "Thunderclap", "Silver Comet", "Night Mirage", "Foxglove", "Iron Anthem",
    "Whisperwind", "River Sable", "Crimson Halo", "Blue Ember", "Lucky Circuit",
    "Prairie Storm", "Amber Dagger", "High Beacon", "Velvet Rocket", "King's Folly",
    "Sunlit Vale", "Winter Tempo", "Harbor Ghost", "Neon Dragon", "Quiet Orbit",
]

def make_horse(rng: random.Random) -> Horse:
    name = rng.choice(HORSE_NAMES) + f" #{rng.randint(1,99)}"
    rating = rng.gauss(75, 5)
    break_speed = rng.uniform(15.5, 17.5) * (rating/75)**0.03
    cruise_speed = rng.uniform(16.0, 18.2) * (rating/75)**0.05
    stamina = rng.uniform(700, 1200) * (rating/75)**0.04
    burst = rng.uniform(60, 120)
    variance = rng.uniform(0.05, 0.22)
    ground_pref = rng.choice(TRACK_CONDITIONS)
    return Horse(name, break_speed, cruise_speed, stamina, burst, variance, ground_pref, rating)

@dataclass
class Card:
    races: List[Race]

    @staticmethod
    def generate(seed: int, num_races: int = 5, runners_range: Tuple[int,int]=(6,10)) -> 'Card':
        rng = random.Random(seed)
        races: List[Race] = []
        for i in range(1, num_races+1):
            going = rng.choices(TRACK_CONDITIONS, weights=[0.35,0.35,0.2,0.1])[0]
            distance = rng.choice([1000, 1200, 1400, 1600, 1800, 2000])
            runners = rng.randint(*runners_range)
            horses = [make_horse(rng) for _ in range(runners)]
            race_seed = rng.randrange(1_000_000_000)
            races.append(Race(i, distance, going, horses, race_seed))
        return Card(races)

class Game:
    def __init__(self, seed: Optional[int]=None):
        self.master_seed = seed if seed is not None else random.randrange(1_000_000)
        self.rng = random.Random(self.master_seed)
        self.card = Card.generate(self.master_seed)
        self.player = Bettor("You", bankroll=1000, is_player=True)
        self.ai_bettors = [Bettor(n, bankroll=self.rng.randint(800, 2000)) for n in [
            "Sharp Sam", "Casual Kim", "Lucky Lee", "Value Vicky", "Whale Walt"]]
        self.tote = Tote(takeout=0.15)
        self.tickets: List[Ticket] = []
        self.results: Dict[int, Dict] = {}

    # ----- Persistence -----
    def save(self, path: str = "savegame.json"):
        data = {
            "seed": self.master_seed,
            "player_bankroll": self.player.bankroll,
            "tickets": [asdict(t) for t in self.tickets],
            "results": self.results,
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        print(f"Saved to {path}")

    def load(self, path: str = "savegame.json"):
        if not os.path.exists(path):
            print("No save found.")
            return
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.__init__(seed=data.get("seed", self.master_seed))
        self.player.bankroll = data.get("player_bankroll", 1000)
        for t in data.get("tickets", []):
            self.tickets.append(Ticket(**t))
        self.results = data.get("results", {})
        print(f"Loaded from {path}")

    # ----- AI betting -----
    def ai_place_bets(self, race: Race):
        # Simple model: sample AI confidence ~  exp(-(rank-1)) with some noise
        # Create latent ratings -> win probs via softmax, then AIs bet proportionally
        latent = []
        for h in race.horses:
            # expected speed proxy
            s = 0.25*h.break_speed + 0.6*h.cruise_speed + 0.15*(h.burst/10)
            s *= 1.0 + (0.02 if h.ground_pref == race.going else 0.0)
            s *= (h.rating/75.0)
            latent.append((h.name, s))
        # softmax
        mx = max(v for _,v in latent)
        probs = [(name, math.exp(v-mx)) for name,v in latent]
        z = sum(p for _,p in probs)
        probs = [(name, p/z) for name,p in probs]

        for ai in self.ai_bettors:
            budget = int(self.rng.uniform(0.05, 0.18) * ai.bankroll)
            # split into 2-6 tickets
            n_tix = self.rng.randint(2,6)
            for _ in range(n_tix):
                stake = max(10, int(budget / n_tix * self.rng.uniform(0.6, 1.4)))
                pick = self.weighted_choice(probs)
                self.tote.add_bet(race.number, "WIN", pick, stake)
                ai.bankroll -= stake

    def weighted_choice(self, weighted: List[Tuple[str,float]]) -> str:
        r = self.rng.random() * sum(w for _,w in weighted)
        acc = 0.0
        for name, w in weighted:
            acc += w
            if r <= acc:
                return name
        return weighted[-1][0]

    # ----- UI helpers -----
    def banner(self):
        print("\n== HORSE RACING & BETTING (CLI) ==")
        print(f"Seed: {self.master_seed} | Bankroll: ${self.player.bankroll}")

    def show_race(self, race: Race, show_odds: bool = True):
        print(f"\nRace {race.number}  Distance: {race.distance_m}m  Going: {race.going}")
        print("Field:")
        for i, h in enumerate(race.horses, start=1):
            line = f" {i}. {h.name:16s} (pref {h.ground_pref[:1]}) cls {h.rating:.0f}"
            if show_odds:
                dec = self.tote.live_decimal_odds(race.number, h.name)
                print(line + f"  | Live WIN: {dec:.2f} ({frac_odds(dec)})")
            else:
                print(line)

    def place_bet_menu(self, race: Race):
        while True:
            try:
                print("\nEnter bet: WIN <horse_no> <stake>   |   or 'done', 'odds', 'field' ")
                raw = input("> ").strip().lower()
                if raw in ("done", "start", "go"):
                    return
                if raw == "field":
                    self.show_race(race, show_odds=True)
                    continue
                if raw == "odds":
                    self.show_race(race, show_odds=True)
                    continue
                if not raw:
                    continue
                parts = raw.split()
                if len(parts) != 3 or parts[0] != "win":
                    print("Syntax: WIN <horse_no> <stake>")
                    continue
                idx = int(parts[1]) - 1
                stake = int(parts[2])
                if idx < 0 or idx >= len(race.horses):
                    print("Invalid horse number.")
                    continue
                if stake <= 0 or stake > self.player.bankroll:
                    print("Invalid stake.")
                    continue
                h = race.horses[idx]
                self.tickets.append(Ticket("WIN", race.number, h.name, stake))
                self.player.bankroll -= stake
                self.tote.add_bet(race.number, "WIN", h.name, stake)
                print(f"Bet accepted: WIN Race {race.number} #{idx+1} {h.name} for ${stake}")
            except Exception as e:
                print(f"Error: {e}")

    def settle_race(self, race: Race, results: List[Tuple[Horse,float]]):
        winner = results[0][0].name
        print("\n=== RESULT ===")
        for pos, (h, t) in enumerate(results[:5], start=1):
            print(f"{pos:>2}. {h.name:16s}  {t:5.1f}s")
        print(f"Winner: {winner}")
        # Settle tickets
        returned = 0
        for t in list(self.tickets):
            if t.race_no != race.number:
                continue
            if t.kind == "WIN" and t.horse_name == winner:
                pay = self.tote.payout(race.number, "WIN", winner, t.stake)
                print(f"Ticket WIN {t.horse_name} ${t.stake}  ->  Payout ${pay}")
                self.player.bankroll += pay
                returned += pay
            else:
                print(f"Ticket {t.kind} {t.horse_name} ${t.stake}  ->  Lost")
            self.tickets.remove(t)
        pool = self.tote.pool_total(race.number, "WIN")
        print(f"Pool ${pool} | Takeout {int(self.tote.takeout*100)}% | Your return this race: ${returned}")

    # ----- Main loop -----
    def play(self):
        self.banner()
        for race in self.card.races:
            print("\n------------------------------")
            # AI construct pools before you see odds
            self.ai_place_bets(race)
            self.show_race(race, show_odds=True)
            print("Type 'odds' anytime to refresh live odds. Place bets before starting the race.")
            self.place_bet_menu(race)
            print("\nStart! Gate opens...")
            results, sectionals = race.simulate()
            self.results[race.number] = {
                "order": [(h.name, round(t,1)) for h,t in results],
                "last_200m": {k: round(v,1) for k,v in sectionals.items()},
            }
            self.settle_race(race, results)
            print(f"Bankroll: ${self.player.bankroll}")
            if self.player.bankroll <= 0:
                print("You are out of funds! Game over.")
                break
            # small menu
            while True:
                cmd = input("(n)ext race  (s)ave  (q)uit > ").strip().lower()
                if cmd in ("n", "next", ""):
                    break
                if cmd in ("s", "save"):
                    self.save()
                elif cmd in ("q", "quit"):
                    print("Thanks for playing!")
                    return
        print("\n=== MEETING COMPLETE ===")
        profit = self.player.bankroll - 1000
        sign = "+" if profit >= 0 else ""
        print(f"Final bankroll: ${self.player.bankroll}  ({sign}{profit})  Seed {self.master_seed}")

# ============================
# Entrypoint
# ============================

def main():
    # Optional seed via args for reproducibility
    seed = None
    if len(sys.argv) >= 2:
        try:
            seed = int(sys.argv[1])
        except ValueError:
            pass
    game = Game(seed)
    game.play()

if __name__ == "__main__":
    main()
