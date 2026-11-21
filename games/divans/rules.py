"""Dīvāns: the rules. No drawing, no engine: plain numbers in, plain numbers out.

Moving day in a five-storey house with no lift. A sofa has to go up the stairwell,
past everything the neighbours keep there, and the cat has decided to ride on it.

  * The sofa hangs between two carrying points. One player holds both ends, one in
    each hand. Two players hold an end each. An end is as high as the hands are.
  * The stairwell drifts past. Things hang from the ceiling and stand on the floor.
    The right end meets each one first and the left end last, and the whole length
    in between has to get past: lift, then follow.
  * A clean pass pays, and a run of clean passes pays more. A bump costs a cushion.
    With no cushions left, the next bump wedges the sofa for good.
  * The cat slides when the sofa tilts. A floor reached with the cat still on pays
    extra. A cat that slid off is back at the next landing.
  * Five floors, about a minute.

Screen units: 320 x 180, y down. `ends` given to update() are the y of the left and
right carrying points, or None while that hand is not seen (the end stays put).

`flow`, if given, is the engine's difficulty dial: .level 0..1, .hit(), .miss().
"""
import random

W, H = 320, 180
CEIL, FLOOR = 34.0, 166.0          # the stairwell's ceiling and floor
SPAN = {1: (115.0, 205.0), 2: (100.0, 220.0)}    # x of the two carrying points, by players
TOP, LOW = 46.0, 124.0             # how high and low an end can go
THICK = 6.0                        # half the sofa's thickness
EASE = 14.0                        # how fast an end follows the hand, 1/s

READY, END_CARD = 3.0, 4.0
FLOORS = 5
FLOOR_S = 12.0                     # seconds of stairwell per floor
WARM_UP = 2                        # the first things bump but cost no cushion
CUSHIONS = 3
CLEAR, NEAR, NEAR_PX = 10, 5, 5.0  # a clean pass; a bonus for one by a whisker
STREAK_N, MULT_MAX = 4, 3          # every 4 clean passes in a row the points go up, to x3
FLOOR_POINTS, CAT_POINTS = 20, 40  # a floor reached; with the cat still on
HOME_POINTS, CUSHION_POINTS = 100, 50
CHEER_GAP = 12.0                   # seconds between two helping hands from the people watching
CHEER_POINTS = 20

CAT_HOLD = 0.22                    # tilt (rise over run) the cat can sit through
CAT_SLIDE = 2.4                    # how fast it slides past that, sofa halves per second per unit of tilt
CAT_HOME = 0.6                     # it creeps back to the middle this fast when the sofa is level

# name: (side, width, (reach from, reach to))
# side "c" hangs from the ceiling and reaches down to y; "f" stands on the floor and reaches up to y;
# "d" is a doorway: both, with the gap between them.
THINGS = {
    "LAMPA":   ("c", 14, (74, 90)),      # a lamp on a cord
    "VELA":    ("c", 46, (66, 78)),      # washing on a line
    "CAURULE": ("c", 10, (80, 94)),      # a pipe elbow
    "KASTES":  ("f", 26, (104, 92)),     # boxes
    "RATI":    ("f", 30, (100, 92)),     # a pram
    "RITENIS": ("f", 40, (98, 88)),      # a bicycle
    "DURVIS":  ("d", 8, (62, 112)),      # a doorway: ceiling to 62, floor from 112, tighter later
}
RANKS = [(0, "r0"), (300, "r1"), (600, "r2"), (800, "r3"), (950, "r4")]


def rank_for(score):
    key = RANKS[0][1]
    for limit, k in RANKS:
        if score >= limit:
            key = k
    return key


class Thing:
    def __init__(self, kind, x, top, bottom):
        self.kind, self.x = kind, x
        self.w = THINGS[kind][1]
        self.top = top             # the ceiling part reaches down to here (None if there is none)
        self.bottom = bottom       # the floor part reaches up to here (None if there is none)
        self.hit = False
        self.done = False          # past the sofa, counted
        self.margin = 99.0         # the closest it came

    @property
    def x1(self):
        return self.x + self.w


class Round:
    def __init__(self, seed=0, rng=None, flow=None, players=1):
        self.rng = rng or random.Random(seed)
        self.flow = flow
        self.n = players
        self.lx, self.rx = SPAN[players]
        self.phase = "READY"       # READY -> PLAY -> END, then self.done
        self.t = 0.0
        self.play = 0.0            # seconds of stairwell behind us
        self.climb = 0.0           # of them, in this house
        self.houses = 0            # sofas delivered: each next house is faster and tighter
        self.done = False
        self.won = False
        self.ends = [96.0, 96.0]   # y of the left and right end
        self.things = []
        self.next_x = 0.0          # distance until the next thing comes in
        self.seen = 0              # things that have come in
        self.floor = 1
        self.score = 0
        self.cushions = CUSHIONS
        self.streak = 0
        self.best_streak = 0
        self.clears = 0
        self.bumps = 0
        self.cat = 0.0             # where the cat sits: -1 the left end, 1 the right end
        self.cat_on = True
        self.cat_rode = True       # still on since the last landing
        self.cat_floors = 0
        self.shake = 0.0           # seconds the sofa still rattles from a bump
        self.cheer_t = 0.0
        self.helped = 0
        self.events = []           # (kind, x, y, info) this tick
        self.messages = []

    # ---- numbers the picture needs -------------------------------------------
    @property
    def left(self):
        return max(0.0, FLOORS * FLOOR_S - self.climb)

    @property
    def mult(self):
        return min(MULT_MAX, 1 + self.streak // STREAK_N)

    @property
    def tilt(self):
        """Rise over run. Positive: the right end is higher."""
        return (self.ends[0] - self.ends[1]) / (self.rx - self.lx)

    @property
    def cheer_ready(self):
        return self.phase == "PLAY" and self.cheer_t <= 0

    def y_at(self, x):
        """The sofa's middle line at x."""
        k = (x - self.lx) / (self.rx - self.lx)
        return self.ends[0] + (self.ends[1] - self.ends[0]) * k

    def cat_xy(self):
        x = (self.lx + self.rx) / 2 + self.cat * (self.rx - self.lx) / 2 * 0.9
        return x, self.y_at(x) - THICK

    def _level(self):
        return self.flow.level if self.flow is not None else 0.4

    def speed(self):
        return 34.0 + 20.0 * self._level() + min(90.0, 14.0 * self.houses)

    # ---- the stairwell ---------------------------------------------------------
    def _spawn(self):
        lv = self._level()
        early = self.seen < WARM_UP
        kinds = ["LAMPA", "KASTES", "CAURULE", "RATI"]
        if not early:
            kinds += ["VELA", "RITENIS"]
            if self.floor >= 2 or self.houses:
                kinds.append("DURVIS")
        last = self.things[-1].kind if self.things else ""
        kind = self.rng.choice([k for k in kinds if k != last] or kinds)
        side, w, (a, b) = THINGS[kind]
        deep = 0.25 if early else min(1.0, 0.35 + 0.5 * lv + 0.08 * (self.floor - 1) + 0.15 * self.houses) * self.rng.uniform(0.6, 1.0)
        top = bottom = None
        if side == "c":
            top = a + (b - a) * deep
        elif side == "f":
            bottom = a + (b - a) * deep
        else:
            squeeze = 8.0 * deep
            top, bottom = a + squeeze, b - squeeze
        self.things.append(Thing(kind, W + 10.0, top, bottom))
        self.seen += 1
        # the next one: far enough that the sofa is clear of this one, closer as it gets harder
        span = self.rx - self.lx
        gap = span * max(1.0, 1.55 - 0.45 * lv - 0.08 * self.houses) + w
        if not early and self.rng.random() < 0.25 + 0.25 * lv:
            gap = w + span * self.rng.uniform(0.6, 0.9)       # a pair: both in reach at once, so the sofa tilts
        self.next_x = gap

    def _touch(self, th):
        """How far the sofa is from th right now (negative: into it), or None when not over it."""
        a, b = max(th.x, self.lx), min(th.x1, self.rx)
        if a > b:
            return None
        ya, yb = self.y_at(a), self.y_at(b)
        gaps = []
        if th.top is not None:
            gaps.append(min(ya, yb) - THICK - th.top)
        if th.bottom is not None:
            gaps.append(th.bottom - (max(ya, yb) + THICK))
        return min(gaps)

    def _bump(self, th):
        th.hit = True
        self.bumps += 1
        self.streak = 0
        self.shake = 0.5
        x = max(self.lx, min(self.rx, th.x + th.w / 2))
        free = self.seen <= WARM_UP and self.bumps <= WARM_UP and self.play < 10.0
        if self.flow:
            self.flow.miss()
        if free:
            self.events.append(("bump", x, self.y_at(x), {"kind": th.kind, "free": True, "cushions": self.cushions}))
            return
        if self.cushions > 0:
            self.cushions -= 1
            self.events.append(("bump", x, self.y_at(x), {"kind": th.kind, "free": False, "cushions": self.cushions}))
        else:
            self.events.append(("stuck", x, self.y_at(x), {"kind": th.kind}))
            self._end(False)

    def _clear(self, th):
        self.clears += 1
        self.streak += 1
        self.best_streak = max(self.best_streak, self.streak)
        near = th.margin <= NEAR_PX
        gain = (CLEAR + (NEAR if near else 0)) * self.mult
        self.score += gain
        if self.flow:
            self.flow.hit()
        self.events.append(("clear", self.lx, self.ends[0], {"points": gain, "near": near, "streak": self.streak,
                                                             "mult": self.mult, "kind": th.kind}))

    def _landing(self):
        self.floor += 1
        gain = FLOOR_POINTS + (CAT_POINTS if self.cat_rode else 0)
        self.score += gain
        if self.cat_rode:
            self.cat_floors += 1
        self.messages.append(("floor", {"n": self.floor, "points": gain, "cat": self.cat_rode}))
        if not self.cat_on:
            self.cat_on, self.cat = True, 0.0
            self.events.append(("cat_back", *self.cat_xy(), {}))
        self.cat_rode = True

    def _home(self):
        """The sofa is in. The next one is already waiting downstairs in the next house,
        and that stairwell is faster and tighter. Moving day ends when a sofa wedges."""
        self.won = True
        self.houses += 1
        bonus = HOME_POINTS + CUSHION_POINTS * self.cushions
        self.score += bonus
        self.messages.append(("home", {"points": bonus, "cushions": self.cushions, "houses": self.houses}))
        self.floor, self.climb = 1, 0.0
        self.cat_rode = True
        if not self.cat_on:
            self.cat_on, self.cat = True, 0.0
            self.events.append(("cat_back", *self.cat_xy(), {}))

    def _end(self, won=False):
        self.phase, self.t = "END", 0.0
        self.messages.append(("stuck", {"floor": self.floor}))

    def cheer(self):
        """The people watching lend a hand: a cushion comes back, or points if none is missing."""
        if not self.cheer_ready:
            return False
        self.cheer_t = CHEER_GAP
        self.helped += 1
        if self.cushions < CUSHIONS:
            self.cushions += 1
            self.messages.append(("cheer", {"cushion": True}))
        else:
            self.score += CHEER_POINTS
            self.messages.append(("cheer", {"cushion": False, "points": CHEER_POINTS}))
        return True

    # ---- the tick --------------------------------------------------------------
    def update(self, dt, ends=(None, None)):
        self.events, self.messages = [], []
        if self.done:
            return
        self.t += dt
        self.shake = max(0.0, self.shake - dt)
        self.cheer_t = max(0.0, self.cheer_t - dt)
        for i in (0, 1):                                   # the ends follow the hands
            want = ends[i] if i < len(ends) else None
            if want is not None:
                want = max(TOP, min(LOW, want))
                self.ends[i] += (want - self.ends[i]) * min(1.0, dt * EASE)
        if self.phase == "READY":
            if self.t >= READY:
                self.phase, self.t = "PLAY", 0.0
                self.messages.append(("go", {}))
            return
        if self.phase == "END":
            if self.t >= END_CARD:
                self.done = True
            return

        self.play += dt
        self.climb += dt
        move = self.speed() * dt
        self.next_x -= move
        if self.next_x <= 0 and self.left > 3.0:
            self._spawn()
        for th in self.things:
            th.x -= move
            if th.done:
                continue
            gap = self._touch(th)
            if gap is not None:
                th.margin = min(th.margin, gap)
                if gap < 0 and not th.hit:
                    self._bump(th)
                    if self.phase != "PLAY":
                        return
            if th.x1 < self.lx:
                th.done = True
                if not th.hit:
                    self._clear(th)
        self.things = [th for th in self.things if th.x1 > -20]

        if self.cat_on:                                    # the cat goes where the sofa slopes
            tilt = self.tilt
            if abs(tilt) > CAT_HOLD:
                over = abs(tilt) - CAT_HOLD
                self.cat += (-1 if tilt > 0 else 1) * over * CAT_SLIDE * dt
            else:
                self.cat -= max(-1.0, min(1.0, self.cat * 4)) * CAT_HOME * dt * (1 if abs(self.cat) > 0.02 else 0)
            if abs(self.cat) >= 1.0:
                x, y = self.cat_xy()
                self.cat_on = self.cat_rode = False
                self.events.append(("cat_off", x, y, {"side": -1 if self.cat < 0 else 1}))

        if self.climb >= self.floor * FLOOR_S and self.floor < FLOORS:
            self._landing()
        if self.left <= 0:
            self._landing_last()

    def _landing_last(self):
        gain = FLOOR_POINTS + (CAT_POINTS if self.cat_rode else 0)
        self.score += gain
        if self.cat_rode:
            self.cat_floors += 1
        self._home()

    def result(self):
        half = self.score // 2
        return {"score": self.score, "by": [self.score - half, half], "rank": rank_for(self.score),
                "details": {"floor": self.floor, "home": self.won, "houses": self.houses, "clears": self.clears, "bumps": self.bumps,
                            "cushions": self.cushions, "cat_floors": self.cat_floors,
                            "best_streak": self.best_streak, "helped": self.helped}}


def carry(r, margin=6.0):
    """Where a careful carrier would hold the two ends right now: level when it can be,
    tilted when two things ask for it. Used by the tests and the balance bot."""
    need = []                                    # (x, lowest y allowed, highest y allowed) for the middle line
    for th in r.things:
        if th.done or th.x > r.rx + 30 or th.x1 < r.lx - 4:
            continue
        lo = th.top + THICK + margin if th.top is not None else TOP
        hi = th.bottom - THICK - margin if th.bottom is not None else LOW
        need.append((th.x - 4, th.x1 + 4, lo, hi))
    if not need:
        return [96.0, 96.0]
    lo, hi = max(n[2] for n in need), min(n[3] for n in need)
    if lo <= hi:                                 # one height does for all of them
        y = max(lo, min(hi, 96.0))
        return [y, y]
    a = max(need, key=lambda n: n[2])            # the one that wants it low, and the one that wants it high
    b = min(need, key=lambda n: n[3])
    xa = a[0] if a[0] > b[1] else a[1]           # the edges that face each other
    xb = b[1] if a[0] > b[1] else b[0]
    if abs(xa - xb) < 1:
        return [96.0, 96.0]
    k = (a[2] - b[3]) / (xa - xb)
    return [max(TOP, min(LOW, a[2] + k * (x - xa))) for x in (r.lx, r.rx)]
