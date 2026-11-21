"""Kanāla pīles: the rules, with no engine, camera or drawing in them.

The engine wrapper (game.py) feeds `Round.update(dt, hands, lunges)` and draws
from the public fields. Everything here is plain Python so it can be tested at
a desk and re-wrapped if the engine's plug-in shape changes.

Inputs per update
  hands   {"L": (x, y) or None, "R": (x, y) or None} in play-field units
          (1280 x 720, origin top left). None means that hand is not tracked.
  lunges  the hands whose lunge fired this frame, for example {"R"}.

The one move is the lunge. A lunge grabs whatever is under that hand.

All numbers are starting values to be tuned on real arms.
"""
import math
import random

W, H = 1280, 720
WATER_TOP, WATER_BOTTOM = 170, 590
LANES = (235, 345, 455)            # where things swim, top to bottom
BASKET = (150, 640)                # where the basket stands on our bank

ROUND = 60.0                       # seconds of one hour on the canal. Hours follow each other for as long as
                                   # the norm is met: there is no last hour
NORM, NORM_STEP = 12, 14           # ducks to catch in the first hour, and how many more every hour after
NORM_POINTS = 5                    # ducks the warden adds to the basket for a norm met
FASTER = 0.2                       # everything swims this much faster every hour
COUNTDOWN = 3.0                    # seconds of "get ready"
VERDICT = 6.0                      # seconds the judge duck holds the floor

GRAB_RX, GRAB_RY = 95, 70          # how close a hand must be to grab (an ellipse)
GRAB_REST = 0.35                   # seconds before the same hand can grab again
SCATTER_R = 260                    # a miss frightens ducks this close
SCATTER_T = 1.1                    # for this long
LEAK_AFTER = 6.0                   # seconds without a catch before the basket leaks
LEAK_EVERY = 3.0                   # then one duck climbs out this often
BREAD_T = 3.0                      # seconds the ducks pile onto the bread
SWAN_GAP = (8.0, 13.0)             # seconds between swans
PAIR_T = 0.30                      # both hands catch a duck within this: one more duck for it
STREAK_N = 3                       # every this many catches in a row without a slip: one more duck
RUSH = 8.0                         # the last seconds: the canal fills up and the basket holds
RUSH_GAP = (0.30, 0.50)            # seconds between arrivals in the rush
TWO_GAP = 0.65                     # two players: ducks arrive this much closer together
CLAP_GAP = 8.0                     # seconds between two claps that count
FREEZE = 1.5                       # a clap startles the ducks: they sit still this long
CLAP_TIP = 9.0                     # a player who has not clapped by now is told about it
CHEER_GAP = 18.0                   # seconds between two loaves thrown for a cheering crowd

# kind: (points, speed range in units per second, grab message key)
KINDS = {
    "PILE":   (1, (90, 150),  "NOKERTA"),
    "ATRA":   (2, (230, 300), "ATRA"),
    "ZELTA":  (5, (420, 460), "ZELTA"),
    "GUMIJA": (0, (70, 110),  "GUMIJA"),
    "BATONS": (0, (60, 100),  "BATONS"),
    "GULBIS": (0, (80, 110),  "SODS"),
}
REAL = ("PILE", "ATRA", "ZELTA")   # the ones that scatter, flock and count
MIX = (("PILE", 62), ("ATRA", 20), ("GUMIJA", 10), ("BATONS", 8))

# What the basket says when it has been carrying ducks for a while.
BASKET_LINES = ("GROZS_1", "GROZS_2", "GROZS_3", "GROZS_4")


class Swimmer:
    def __init__(self, kind, x, y, vx):
        self.kind = kind
        self.x, self.y, self.vx = x, y, vx
        self.home_y = y
        self.scared = 0.0          # seconds left of fleeing
        self.frozen = 0.0          # seconds left of sitting still after a clap
        self.age = 0.0
        self.gone = False

    @property
    def facing(self):
        return 1 if self.vx >= 0 else -1


def hand_names(player):
    """The two hands of player 0 or 1."""
    return ("L", "R") if player == 0 else ("L2", "R2")


def owner(hand):
    return 1 if hand.endswith("2") else 0


class Round:
    def __init__(self, seed=0, players=1):
        self.players = players     # 1, or 2: four hands in the same canal, one basket
        self.by = [0] * players    # points each player put in the basket
        self.rng = random.Random(seed)
        self.phase = "GATAVS"      # GATAVS -> SPELE -> BEIGAS, then self.done
        self.t = 0.0               # seconds inside the current phase
        self.left = ROUND          # seconds of this hour left
        self.hour = 0              # hours behind us with the norm met
        self.hour_caught = 0       # ducks caught this hour
        self.done = False

        self.score = 0             # ducks in the basket
        self.caught = 0            # real ducks grabbed, whatever happened to them later
        self.fines = 0             # times the swan was touched
        self.fooled = 0            # impostors grabbed
        self.escaped = 0           # ducks that climbed back out
        self.misses = 0
        self.streak = 0            # catches in a row with no miss, impostor or swan
        self.best_streak = 0
        self.pairs = 0             # two-hand catches
        self.together = 0          # two players catching at the same moment
        self.rush = False          # the last seconds are on
        hands = [h for i in range(players) for h in hand_names(i)]
        self._last_catch = {h: -9.0 for h in hands}   # phase time of each hand's last real catch
        self.cheer_cd = 5.0        # seconds until the crowd can earn the next loaf
        self.cheers = 0
        self.clap_cd = 0.0         # seconds until a clap counts again
        self.claps = 0
        self._tipped = False

        self.swimmers = []
        self.splashes = []         # [x, y, age]
        self.floaters = []         # [text key, x, y, age, extra dict]
        self.sounds = []           # sound keys fired this update, cleared every update
        self.grab = {h: 0.0 for h in hands}   # seconds left of each hand's closed fist
        self.banner = None         # (text key, seconds left): the big line across the top
        self.bread = None          # dict x, y, t while the bread is in the water
        self.granny_x = None       # where she stands while throwing

        self._spawn = 0.5
        self._swan = self.rng.uniform(6.0, 9.0)
        self._gold_at = self.rng.uniform(22.0, 34.0)
        self._bread_at = self.rng.uniform(38.0, 48.0)
        self._since_catch = 0.0
        self._leak = LEAK_EVERY
        self._basket_talk = 12.0

    # ------------------------------------------------------------ helpers
    def _say(self, key, x, y, **extra):
        self.floaters.append([key, x, y, 0.0, extra])

    def _banner(self, key, seconds=1.6):
        self.banner = (key, seconds)

    def _add(self, kind, lane=None, side=None, x=None):
        lo, hi = KINDS[kind][1]
        side = self.rng.choice((-1, 1)) if side is None else side
        y = LANES[self.rng.randrange(3) if lane is None else lane] + self.rng.uniform(-18, 18)
        if x is None:
            x = -120 if side > 0 else W + 120
        s = Swimmer(kind, x, y, side * self.rng.uniform(lo, hi) * self.pace)
        self.swimmers.append(s)
        return s

    @property
    def norm(self):
        """Ducks to catch this hour."""
        n = NORM + NORM_STEP * self.hour
        return n * 3 // 2 if self.players == 2 else n     # four hands and a busier canal: half as many again

    @property
    def pace(self):
        return 1.0 + FASTER * min(6, self.hour)

    def _pick_kind(self):
        n = self.rng.uniform(0, sum(w for _, w in MIX))
        for kind, w in MIX:
            n -= w
            if n <= 0:
                return kind
        return "PILE"

    def _gap(self):
        """Seconds between arrivals: the canal gets busier as the round goes on."""
        if self.rush:
            return self.rng.uniform(*RUSH_GAP)
        busy = 1.0 - self.left / ROUND
        gap = self.rng.uniform(0.9, 1.5) - 0.5 * busy
        return gap * (TWO_GAP if self.players == 2 else 1.0)

    # ------------------------------------------------------------ the one move
    def _lunge(self, hand, pos):
        if self.grab[hand] > 0 or pos is None:
            return
        self.grab[hand] = GRAB_REST
        hx, hy = pos
        best, best_d = None, 1.0
        for s in self.swimmers:
            d = ((s.x - hx) / GRAB_RX) ** 2 + ((s.y - hy) / GRAB_RY) ** 2
            if d < best_d:
                best, best_d = s, d
        if best is None:
            self._miss(hx, hy)
            return
        kind = best.kind
        points, _, key = KINDS[kind]
        if kind == "GULBIS":
            # The swan is an official. It stays, hisses, and fines you one duck.
            self.fines += 1
            self.streak = 0
            lost = 1 if self.score > 0 else 0
            self.score -= lost
            self.by[owner(hand)] = max(0, self.by[owner(hand)] - lost)
            self._say("SSS", best.x, best.y - 150)
            self._say("SODS", hx, hy - 40, lost=lost)
            self._banner("GULBI_NEAIZTIEC", 2.0)
            self.sounds.append("sods")
            best.vx *= 1.6
            return
        best.gone = True
        if kind in REAL:
            self.caught += 1
            self.hour_caught += 1
            self.score += points
            me = owner(hand)
            self.by[me] += points
            self._since_catch = 0.0
            self._leak = LEAK_EVERY
            self._say(key, hx, hy - 40, points=points)
            self.sounds.append("zelta" if kind == "ZELTA" else "pek")
            if kind == "ZELTA":
                self._banner("ZELTA_PILE", 2.0)
            self.streak += 1
            self.best_streak = max(self.best_streak, self.streak)
            mine = hand_names(me)
            other = mine[0] if hand == mine[1] else mine[1]
            self._last_catch[hand] = self.t
            theirs = [h for h in self._last_catch if owner(h) != me
                      and self.t - self._last_catch[h] <= PAIR_T]
            if self.t - self._last_catch[other] <= PAIR_T:
                self._last_catch[hand] = self._last_catch[other] = -9.0
                self.pairs += 1
                self.score += 1
                self.by[me] += 1
                self._say("DUBULTA", (hx + W / 2) / 2, hy - 110, points=1)
                self.sounds.append("zelta")
            elif theirs:                      # the two players caught one each at the same moment
                self._last_catch[hand] = -9.0
                for h in theirs:
                    self._last_catch[h] = -9.0
                self.together += 1
                self.score += 2
                self.by = [n + 1 for n in self.by]
                self._say("KOPA", W / 2, hy - 110, points=2)
                self.sounds.append("zelta")
            elif self.streak % STREAK_N == 0:
                self.score += 1
                self._say("SERIJA", hx, hy - 110, n=self.streak, points=1)
                self.sounds.append("serija")
        else:
            # An impostor. Nothing for the basket, and the real ducks enjoy it.
            self.fooled += 1
            self.streak = 0
            self._say(key, hx, hy - 40)
            self.sounds.append("pikst" if kind == "GUMIJA" else "bled")
            for s in self.swimmers:
                if s.kind in REAL and not s.gone:
                    self._say("HA", s.x, s.y - 70)

    def _miss(self, hx, hy):
        self.misses += 1
        self.streak = 0
        if WATER_TOP - 40 <= hy <= WATER_BOTTOM + 40:
            self.splashes.append([hx, hy, 0.0])
            self._say("PLUNKS", hx, hy - 60)
            self.sounds.append("plunks")
        for s in self.swimmers:
            if s.kind in REAL and math.hypot(s.x - hx, s.y - hy) < SCATTER_R:
                s.scared = SCATTER_T
                away = 1 if s.x >= hx else -1
                s.vx = away * max(abs(s.vx), 260)

    # ------------------------------------------------------------ bread, and the people watching
    def _throw_bread(self, banner, ducks):
        bx = self.rng.uniform(420, 900)
        self.bread = {"x": bx, "y": LANES[1], "t": 0.0}
        self.granny_x = bx
        self._banner(banner, 2.0)
        self.sounds.append("maize")
        for i in range(ducks):       # word gets round fast
            self._add("PILE", side=(-1 if i % 2 else 1))

    @property
    def cheer_ready(self):
        return self.phase == "SPELE" and self.cheer_cd <= 0 and not self.bread and not self.rush

    def cheer(self):
        """The crowd behind the player cheered: the granny throws a loaf for them,
        and the ducks pile onto it within reach."""
        if not self.cheer_ready:
            return False
        self.cheer_cd = CHEER_GAP
        self.cheers += 1
        self._throw_bread("PUBLIKA", 3)
        return True

    # ------------------------------------------------------------ per frame
    def clap(self, x=W / 2, y=LANES[1]):
        """The player clapped: every real duck in sight freezes for a moment,
        and the swan takes offence and leaves."""
        if self.phase != "SPELE" or self.clap_cd > 0:
            return False
        self.clap_cd = CLAP_GAP
        self.claps += 1
        self._say("PLAUKS", x, y - 60)
        self.sounds.append("plauks")
        for s in self.swimmers:
            if not -60 < s.x < W + 60:
                continue
            if s.kind in REAL and s.scared <= 0:
                s.frozen = FREEZE
            elif s.kind == "GULBIS":
                s.scared = 1.5
        return True

    def update(self, dt, hands=None, lunges=()):
        hands = hands or {}
        self.sounds = []
        self.t += dt
        for h in self.grab:
            self.grab[h] = max(0.0, self.grab[h] - dt)
        for f in self.floaters:
            f[3] += dt
        self.floaters = [f for f in self.floaters if f[3] < 1.4]
        for s in self.splashes:
            s[2] += dt
        self.splashes = [s for s in self.splashes if s[2] < 0.5]
        if self.banner:
            key, left = self.banner
            self.banner = (key, left - dt) if left - dt > 0 else None

        if self.phase == "GATAVS":
            self._move(dt)
            if self.t >= COUNTDOWN:
                self.phase, self.t = "SPELE", 0.0
                self._banner("KER", 1.2)
                self.sounds.append("sakums")
            return

        if self.phase == "BEIGAS":
            self._move(dt)          # everyone swims off, the basket is opened
            if self.t >= VERDICT:
                self.done = True
            return

        # ---- SPELE
        self.left = max(0.0, ROUND * (self.hour + 1) - self.t)
        if not self.rush and self.left <= RUSH:
            self.rush = True
            self._banner("STEIGA", 2.0)
            self.sounds.append("maize")
            self._spawn = 0.0
        for hand in lunges:
            if hand in self.grab:
                self._lunge(hand, hands.get(hand))

        self._spawn -= dt
        if self._spawn <= 0:
            self._add(self._pick_kind())
            self._spawn = self._gap()

        self._swan -= dt
        if self._swan <= 0:
            self._add("GULBIS")
            self._swan = self.rng.uniform(*SWAN_GAP)

        if self._gold_at is not None and self.t >= self._gold_at:
            self._gold_at = None
            self._add("ZELTA")
            self.sounds.append("zelta_nak")

        self.cheer_cd = max(0.0, self.cheer_cd - dt)
        self.clap_cd = max(0.0, self.clap_cd - dt)
        if not self._tipped and self.t >= CLAP_TIP and not self.banner:
            self._tipped = True
            if not self.claps:
                self._banner("SASIT", 2.5)
        if self._bread_at is not None and self.t >= self._bread_at and not self.bread:
            self._bread_at = None
            self._throw_bread("MAIZE", 5)
        if self.bread:
            self.bread["t"] += dt
            if self.bread["t"] >= BREAD_T + 0.6:
                self.bread = None
                self.granny_x = None
                for s in self.swimmers:
                    if s.kind in REAL:
                        s.vx = self.rng.choice((-1, 1)) * self.rng.uniform(*KINDS[s.kind][1])

        # The basket is not secure.
        self._since_catch += dt
        if self.score > 0 and self._since_catch > LEAK_AFTER and not self.rush:
            self._leak -= dt
            if self._leak <= 0:
                self._leak = LEAK_EVERY
                self.score -= 1
                self.escaped += 1
                s = self._add("PILE", lane=2, side=1, x=BASKET[0] + 60)
                s.y = WATER_BOTTOM - 40
                s.scared = 0.8
                s.vx = 280
                self._say("AIZBEGA", BASKET[0] + 40, BASKET[1] - 150)
                self.sounds.append("aizbega")
        self._basket_talk -= dt
        if self._basket_talk <= 0:
            self._basket_talk = self.rng.uniform(9.0, 13.0)
            if self.score >= 3:
                self._say(self.rng.choice(BASKET_LINES), BASKET[0] + 40, BASKET[1] - 150)

        self._move(dt)

        if self.left <= 0 and self.hour_caught >= self.norm:
            # The norm is met: the warden adds a few ducks of his own and the next hour
            # starts, with more to catch and everything swimming faster.
            self.hour += 1
            self.hour_caught = 0
            self.rush = False
            self.score += NORM_POINTS
            self.by[0] += NORM_POINTS
            self._banner("NORMA", 2.2)
            self.sounds.append("maize")
            self.left = ROUND
        elif self.left <= 0:
            self.phase, self.t = "BEIGAS", 0.0
            self.bread = None
            self.granny_x = None
            self.sounds.append("svilpe")
            # all ducks are let go
            for i in range(min(self.score, 12)):
                s = self._add("PILE", lane=2, side=1, x=BASKET[0] + 40 + i * 14)
                s.y = WATER_BOTTOM - 50 + (i % 3) * 14
                s.vx = 220 + 25 * (i % 5)
            for s in self.swimmers:
                s.vx = (1 if s.vx >= 0 else -1) * max(abs(s.vx), 200)

    def _move(self, dt):
        for s in self.swimmers:
            s.age += dt
            target_y = s.home_y
            if s.frozen > 0 and s.scared <= 0:
                s.frozen -= dt
            elif s.scared > 0:
                s.scared -= dt
                s.x += s.vx * 1.6 * dt
                if s.scared <= 0:
                    lo, hi = KINDS[s.kind][1]
                    s.vx = s.facing * self.rng.uniform(lo, hi)
            elif self.bread and s.kind in REAL and self.bread["t"] < BREAD_T:
                # everyone piles onto the bread and mills about on it
                dx = self.bread["x"] - s.x
                if abs(dx) > 70:
                    s.vx = math.copysign(300, dx)
                    s.x += s.vx * dt
                else:
                    s.x += math.sin(s.age * 9 + s.home_y) * 60 * dt
                target_y = self.bread["y"] + (s.home_y - LANES[1]) * 0.45
            else:
                s.x += s.vx * dt
            s.y += (target_y - s.y) * min(1.0, 4 * dt)
            if s.x < -200 or s.x > W + 200:
                s.gone = True
        self.swimmers = [s for s in self.swimmers if not s.gone]

    # ------------------------------------------------------------ result
    def verdict_key(self):
        """Which line the judge duck reads out."""
        if self.score == 0:
            return "SPRIEDUMS_0"
        if self.score % 10 == 1 and self.score % 100 != 11:
            return "SPRIEDUMS_1"
        return "SPRIEDUMS_N"

    def result(self):
        return {"score": self.score,
                "details": {"caught": self.caught, "hours": self.hour, "fines": self.fines,
                            "fooled": self.fooled, "escaped": self.escaped,
                            "pairs": self.pairs, "streak": self.best_streak, "cheers": self.cheers,
                            "claps": self.claps, "together": self.together, "by": list(self.by)}}
