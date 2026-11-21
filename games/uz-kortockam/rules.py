"""Uz kortočkām: the rules, with no engine, camera or drawing in them.

The engine wrapper feeds `Round.update(dt, depth, lean, events)` and draws
from the public fields. Everything here is plain Python so it can be tested
at a desk and wrapped in whatever start/update/draw shape the engine fixes.

Inputs per update
  depth   0.0 standing .. 1.0 full squat (fraction of the player's own range)
  lean    -1.0 left .. +1.0 right
  events  set of action names that fired this frame: "SEKLINA", "VICINI"

All numbers are starting values to be tuned on real legs.
"""
import random

LINE = 0.60            # squat depth the player must stay under (at or above)
STAND = 0.20           # depth at or below this counts as standing up
STRIPES = 4            # lives: the stripes on the knockoff tracksuit
UP_GRACE = 1.5         # seconds above the line before a stripe peels off
SEED_COOLDOWN = 0.35   # seconds between two cracked seeds
LEAN_NEEDED = 0.40     # how far to lean for the tram
LEAN_HOLD = 1.0        # seconds of lean needed while the tram passes
STAGE_2, STAGE_3 = 30.0, 60.0
CLOSING = 90.0         # the market closes every this many seconds: whoever is still down is paid for it,
                       # and the night market opens, with less time between one thing and the next.
                       # Nothing but the stripes ends the round
CLOSING_BONUS = 150    # points for every stripe still on the tracksuit at closing time

WARN = {"TRAMVAJS": 1.5, "VECMAMINA": 1.5, "BALOZI": 0.0}
WINDOW = {"TRAMVAJS": 2.5, "VECMAMINA": 3.5, "BALOZI": 6.0}
DROP_BACK = 1.5        # seconds allowed to get back down after the babushka
GAP = {1: (5.0, 7.0), 2: (3.5, 5.0), 3: (2.2, 3.5)}   # pause between events
BABUSHKA_BONUS = 3     # seeds she hands you for being polite
PIGEON_THEFT = 1.0     # seconds per stolen seed while pigeons sit on the bag
CHEER_GAP = 10.0       # seconds between two handfuls of seeds from a cheering crowd
CHEER_SEEDS = 2

# What the babushka carries, by how many times she has passed.
CARGO = ["TIKLINS", "KARPA", "PAKLAJS", "SKAPIS", "SKRITULSLIDAS"]

# Rank by seconds held. The words are in strings.toml under [rank].
RANKS = [(0, "r0"), (15, "r1"), (35, "r2"), (60, "r3"), (CLOSING, "r4")]


def rank_for(seconds):
    title = RANKS[0][1]
    for limit, name in RANKS:
        if seconds >= limit:
            title = name
    return title


class Round:
    def __init__(self, seed=0):
        self.rng = random.Random(seed)
        self.phase = "GATAVS"      # GATAVS (get down) -> SPELE -> BEIGAS
        self.t = 0.0               # seconds held
        self.seeds = 0
        self.stripes = STRIPES
        self.won = False           # held until the market closed, at least once
        self.closings = 0          # times the market has closed with the player still down
        self.bonus = 0
        self.up_timer = 0.0
        self.seed_cd = 0.0
        self.excused = 0.0         # seconds during which standing is allowed
        self.event = None          # dict: kind, state WARN/LIVE, t, side, ok...
        self.next_event = 4.0
        self.babushka_passes = 0
        self.since_babushka = 0.0
        self.theft = 0.0
        self.cheer_cd = 4.0        # seconds until the crowd can earn the next handful
        self.cheers = 0
        self._gift = False         # the crowd cheered since the last frame
        self.messages = []         # text keys raised this frame, for the HUD
        self.sounds = []           # sound keys raised this frame

    # ---- read-only helpers for the wrapper -------------------------------
    @property
    def stage(self):
        return 1 if self.t < STAGE_2 else 2 if self.t < STAGE_3 else 3

    @property
    def score(self):
        return self.seeds * int(self.t) + self.bonus

    @property
    def over(self):
        return self.phase == "BEIGAS"

    def result(self):
        return {"score": self.score, "seeds": self.seeds,
                "seconds": int(self.t), "rank": rank_for(self.t), "won": self.won, "closings": self.closings}

    # ---- the people watching ----------------------------------------------
    @property
    def cheer_ready(self):
        return self.phase == "SPELE" and self.cheer_cd <= 0

    def cheer(self):
        """The crowd behind the player cheered: friends toss a few seeds into the bag.
        Call before update; the message comes out with that frame's messages."""
        if not self.cheer_ready:
            return False
        self.cheer_cd = CHEER_GAP
        self.cheers += 1
        self._gift = True
        return True

    # ---- the frame --------------------------------------------------------
    def update(self, dt, depth, lean=0.0, events=()):
        self.messages, self.sounds = [], []
        if self.phase == "BEIGAS":
            return
        down = depth >= LINE
        if self.phase == "GATAVS":
            if down:
                self.phase = "SPELE"
                self.messages.append("AIZIET")
            return

        self.t += dt
        self.cheer_cd = max(0.0, self.cheer_cd - dt)
        if self._gift:
            self._gift = False
            self.seeds += CHEER_SEEDS
            self.messages.append("PUBLIKA")
            self.sounds.append("DAVANA")
        self.since_babushka += dt
        self.seed_cd = max(0.0, self.seed_cd - dt)
        self.excused = max(0.0, self.excused - dt)

        self._events(dt, depth, lean, events)
        if self.over:
            return
        if self.t >= CLOSING * (self.closings + 1):      # closing time, and still down: paid, and on it goes
            self.closings += 1
            self.won = True
            self.bonus += CLOSING_BONUS * self.stripes
            self.messages.append("SLEDZAS")
            self.sounds.append("UZVARA")

        # Seeds: hand to mouth, only while down and with no pigeons on the bag.
        pigeons = self.event and self.event["kind"] == "BALOZI"
        if "SEKLINA" in events and down and not pigeons and self.seed_cd == 0:
            self.seeds += 1
            self.seed_cd = SEED_COOLDOWN
            self.sounds.append("KRAKS")

        # Rising without an excuse peels a stripe.
        if down or self.excused > 0:
            self.up_timer = 0.0
        else:
            self.up_timer += dt
            if self.up_timer >= UP_GRACE:
                self.up_timer = 0.0
                self._lose_stripe("TUPIES")

    # ---- events -----------------------------------------------------------
    def _events(self, dt, depth, lean, events):
        ev = self.event
        if ev is None:
            self.next_event -= dt
            if self.next_event <= 0:
                self._start_event()
            return

        ev["t"] += dt
        kind = ev["kind"]
        if ev["state"] == "WARN":
            if kind == "VECMAMINA":
                self.excused = max(self.excused, 0.1)   # early manners are fine
                if depth <= STAND:
                    ev["ok"] = True
            if ev["t"] >= WARN[kind]:
                ev["state"], ev["t"] = "LIVE", 0.0
            return

        if kind == "TRAMVAJS":
            if lean * ev["side"] >= LEAN_NEEDED:
                ev["held"] += dt
            if ev["t"] >= WINDOW[kind]:
                if ev["held"] >= LEAN_HOLD:
                    self.messages.append("NOTUREJIES")
                else:
                    self._lose_stripe("SAGRIEZIES")
                self._end_event()
        elif kind == "VECMAMINA":
            self.excused = max(self.excused, 0.1)
            if depth <= STAND and not ev["ok"]:
                ev["ok"] = True
            if ev["t"] >= WINDOW[kind]:
                if ev["ok"]:
                    self.seeds += BABUSHKA_BONUS
                    self.messages.append("PIEKLAJIGI")
                    self.excused = DROP_BACK
                else:
                    self._lose_stripe("NEPIEKLAJIGI")
                self.babushka_passes += 1
                self.since_babushka = 0.0
                self._end_event()
        elif kind == "BALOZI":
            if "VICINI" in events:
                self.messages.append("PROM")
                self.sounds.append("SPARNI")
                if self.stage == 3:          # the paying pigeons leave a coin
                    self.seeds += 1
                self._end_event()
                return
            self.theft += dt
            while self.theft >= PIGEON_THEFT:
                self.theft -= PIGEON_THEFT
                if self.seeds > 0:
                    self.seeds -= 1
                    self.sounds.append("KNABIS")
            if ev["t"] >= WINDOW[kind]:
                self._end_event()

    def _start_event(self):
        # The babushka is the only leg rest, so she is never away for long.
        if self.since_babushka > 18.0:
            kind = "VECMAMINA"
        else:
            kind = self.rng.choices(["TRAMVAJS", "VECMAMINA", "BALOZI"],
                                    weights=[3, 2, 3])[0]
        self.event = {"kind": kind, "state": "WARN", "t": 0.0, "ok": False,
                      "held": 0.0, "side": self.rng.choice([-1, 1]),
                      "cargo": CARGO[min(self.babushka_passes, len(CARGO) - 1)],
                      "stage": self.stage}
        if WARN[kind] == 0:
            self.event["state"] = "LIVE"
        self.theft = 0.0
        self.messages.append(kind)

    def _end_event(self):
        self.event = None
        lo, hi = GAP[self.stage]
        self.next_event = self.rng.uniform(lo, hi) * max(0.4, 1.0 - 0.25 * self.closings)

    def _lose_stripe(self, why):
        self.stripes -= 1
        self.messages.append(why)
        self.sounds.append("SVITRA")
        if self.stripes <= 0:
            self.phase = "BEIGAS"
            self.event = None
            self.messages.append("KAJAS_PADEVAS")
