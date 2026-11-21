"""Lāstekas: the rules. No drawing, no engine: plain numbers in, plain numbers out.

March in Riga. Icicles grow on the eaves of an old house and you are standing
under them, because somebody has to. Your whole body is in the picture.

  * An icicle grows, then trembles, then falls.
  * Touch one with a hand while it hangs and it snaps off: points.
  * Punch a falling one out of the air with a hand: more points.
  * Let one land on your head or shoulders and it costs a hat (you have three).
  * The caretaker on the roof shovels snow down now and then. The shadow on the
    pavement shows where. Do not stand there.
  * The last seconds are the thaw: everything comes down and pays double.

The body arrives as joints in screen units, one dict per player:
{"nose": (x, y), "l_wrist": ..., "l_shoulder": ...}. An empty dict is a player
the camera has lost for a moment; nothing can hit them and they can touch nothing.

`flow`, if given, is the engine's difficulty dial: .level 0..1, .hit(), .miss().
"""
import random

W, H = 320, 180
EAVE = 34                # y of the roof edge the icicles hang from
FLOOR = 168              # y of the pavement
SPAN = {1: (96, 224), 2: (48, 272)}     # icicles hang between these x, by number of players

READY = 2.5              # seconds before the first icicle
ROUND = 60.0             # seconds of one winter. Winters follow each other until the hats run out
WINTER_HARDER = 0.12     # every winter after the first adds this much to the level
TOP_LEVEL = 1.8          # and this is as hard as it gets
THAW = 10.0              # the last seconds: the thaw
END_CARD = 3.5
LIVES = 3

FULL = (20, 32)          # how long an icicle gets, shortest and longest
GROW = (3.4, 1.9)        # seconds to full length: easiest, hardest
GAP = (1.5, 0.75)        # seconds between new icicles: easiest, hardest
THAW_GAP = 0.55          # in the thaw the gap shrinks to this share
SHAKE = 0.9              # seconds an icicle trembles before it falls
GRAVITY = 320.0
MIN_APART = 16           # hanging icicles keep this far from each other
WARM_UP = 9.0            # for this long nothing grows right above a head
SPARE = 0.8              # after the warm-up, the share of overhead icicles a beginner is spared
OVERHEAD = 20.0          # "right above": this close to a nose
TOUCH_LEN = 8            # shorter than this, a hand cannot snap it yet

HAND_R = 8.0             # a wrist this close to the tip snaps or smashes it
HEAD_R = 7.0             # the tip this close to the nose is a hit
ARM_R = 4.5              # and this close to an elbow
HURT = 1.4               # seconds nothing else can hit you after a hit
NEAR = 22.0              # an icicle landing this close to your head is a near miss

SNAP, SMASH, NEAR_POINTS, LIFE_POINTS = 10, 15, 5, 50
STREAK_N, MAX_MULT = 5, 3        # every 5 in a row with no hit: x2, then x3

SNOW_FIRST = 11.0        # the caretaker starts after this
SNOW_EVERY = (11.0, 15.0)
SNOW_W = 46              # width of the heap: one step or a good lean gets a head out from under it
SNOW_WARN = 1.8          # seconds the shadow shows before the snow lands
SNOW_LIE = 1.2           # seconds the heap lies on the pavement

CHEER_GAP = 14.0         # seconds between two spells of sun earned by a cheering crowd
SUN = 4.0                # seconds the sun stays out: icicles shine and pay double

HANDS = ("l_wrist", "r_wrist")
RANKS = [(0, "r0"), (250, "r1"), (600, "r2"), (1000, "r3"), (1500, "r4")]


def rank_for(score):
    key = RANKS[0][1]
    for limit, k in RANKS:
        if score >= limit:
            key = k
    return key


class Icicle:
    def __init__(self, x, full):
        self.x, self.full = x, full
        self.len = 2.0
        self.state = "grow"        # grow -> shake -> fall, then gone
        self.t = 0.0               # seconds trembling
        self.y = 0.0               # how far it has fallen
        self.vy = 0.0
        self.gone = False

    @property
    def tip(self):
        return EAVE + self.y + self.len


def _near(p, x, y, r):
    return p is not None and (p[0] - x) ** 2 + (p[1] - y) ** 2 <= r * r


def hand_at(body, x, y, r=HAND_R):
    """Which wrist of this body is within r of the point, or None. Only a raised
    hand counts, one at shoulder height or above: an arm hanging at your side
    does not punch anything."""
    for n in HANDS:
        w, sh = body.get(n), body.get(n[0] + "_shoulder")
        if _near(w, x, y, r) and (sh is None or w[1] <= sh[1] + 2):
            return n
    return None


def struck(body, x, y):
    """Does a tip at (x, y) hit this body? Head, arms, or the line of the shoulders."""
    if _near(body.get("nose"), x, y, HEAD_R):
        return True
    if _near(body.get("l_elbow"), x, y, ARM_R) or _near(body.get("r_elbow"), x, y, ARM_R):
        return True
    a, b = body.get("l_shoulder"), body.get("r_shoulder")
    if a and b:
        lo, hi = min(a[0], b[0]) - 2, max(a[0], b[0]) + 2
        top = min(a[1], b[1])
        return lo <= x <= hi and top <= y <= top + 8
    return False


class Round:
    def __init__(self, seed=0, rng=None, flow=None, players=1):
        self.rng = rng or random.Random(seed)
        self.flow = flow
        self.n = players
        self.span = SPAN[players]
        self.phase = "READY"       # READY -> PLAY -> END, then self.done
        self.t = 0.0
        self.left = ROUND
        self.done = False
        self.won = False           # at least one player saw a spring
        self.winter = 0            # winters got through
        self.thaw = False

        self.scores = [0] * players
        self.lives = [LIVES] * players
        self.hurt = [0.0] * players        # seconds of being untouchable left
        self.streak = [0] * players
        self.best_streak = 0
        self.snaps = self.smashes = self.hits = self.near = self.buried = 0

        self.icicles = []
        self.next = 0.4
        self.snow = None           # dict x, t, state: "warn" or "lie"
        self.next_snow = SNOW_FIRST
        self.sun = 0.0             # seconds of sun left
        self.cheer_cd = 6.0
        self.cheers = 0

        self.events = []           # (kind, x, y, info) this tick, for effects and sounds
        self.messages = []         # (key, fields) this tick

    # ---- helpers ----------------------------------------------------------
    @property
    def score(self):
        return sum(self.scores)

    def alive(self, i):
        return self.lives[i] > 0

    def _level(self):
        if self.flow is not None:
            base = max(0.0, min(1.0, self.flow.level))
        else:
            base = min(1.0, 0.1 + 0.7 * self.t / ROUND)
        return min(TOP_LEVEL, base + WINTER_HARDER * self.winter)

    def mult(self, i):
        m = min(MAX_MULT, 1 + self.streak[i] // STREAK_N)
        return m * (2 if self.thaw else 1) * (2 if self.sun > 0 else 1)

    def _event(self, kind, x, y, **info):
        self.events.append((kind, x, y, info))

    @property
    def cheer_ready(self):
        return self.phase == "PLAY" and self.cheer_cd <= 0 and self.sun <= 0

    def cheer(self):
        """The crowd behind the player cheered: the sun comes out for a moment.
        Every icicle shines and pays double."""
        if not self.cheer_ready:
            return False
        self.cheer_cd = CHEER_GAP
        self.cheers += 1
        self.sun = SUN
        self.messages.append(("sun", {}))
        self._event("sun", W / 2, 20)
        return True

    # ---- icicles ----------------------------------------------------------
    def _spawn(self, bodies):
        lo, hi = self.span
        heads = [b["nose"][0] for b in bodies if b.get("nose")]
        # right above a head: never in the warm-up, and less often the gentler the round is
        spare = 1.0 if self.t < WARM_UP else SPARE * (1.0 - self._level())
        for _ in range(8):
            x = self.rng.uniform(lo, hi)
            if any(abs(x - h) < OVERHEAD for h in heads) and self.rng.random() < spare:
                continue
            if all(abs(x - c.x) >= MIN_APART for c in self.icicles if c.state != "fall"):
                self.icicles.append(Icicle(x, self.rng.uniform(*FULL)))
                return

    def _gain(self, i, base, kind, x, y):
        pts = base * self.mult(i)
        self.scores[i] += pts
        self.streak[i] += 1
        self.best_streak = max(self.best_streak, self.streak[i])
        if self.flow:
            self.flow.hit()
        self._event(kind, x, y, player=i, points=pts, mult=self.mult(i), streak=self.streak[i])

    def _hit(self, i, why, x, y):
        self.lives[i] -= 1
        self.hurt[i] = HURT
        self.streak[i] = 0
        self.hits += 1
        if self.flow:
            self.flow.miss()
        self._event(why, x, y, player=i, lives=self.lives[i])
        if self.lives[i] <= 0:
            self.messages.append(("out", {"player": i}))
            if not any(self.alive(k) for k in range(self.n)):
                self._end(False)

    def _spring(self):
        """A winter is over: every hat still on pays, and the next winter starts, harder.
        There is no last winter. The round ends when the hats do."""
        self.won = True
        self.winter += 1
        self.thaw = False
        for i in range(self.n):
            if self.alive(i):
                bonus = LIFE_POINTS * self.lives[i]
                self.scores[i] += bonus
                self.messages.append(("bonus", {"player": i, "n": bonus}))
        self.messages.append(("spring", {"winter": self.winter}))
        for c in self.icicles:
            c.gone = True
        self.next = 2.5                                   # a breath of spring before it starts again
        self.next_snow = max(self.next_snow, 8.0)

    def _end(self, won=False):
        self.phase, self.t = "END", 0.0
        self.messages.append(("lost", {}))

    def _icicle(self, c, dt, bodies, grow_s):
        live = [i for i in range(self.n) if self.alive(i) and bodies[i]]
        if c.state == "grow":
            c.len = min(c.full, c.len + c.full / grow_s * dt)
            if c.len >= c.full:
                c.state, c.t = "shake", 0.0
                self._event("shake", c.x, c.tip)
        elif c.state == "shake":
            c.t += dt
            if c.t >= SHAKE:
                c.state = "fall"
                self._event("fall", c.x, c.tip)
        if c.state in ("grow", "shake"):
            if c.len >= TOUCH_LEN:
                for i in live:
                    if hand_at(bodies[i], c.x, c.tip - 2):
                        c.gone = True
                        self.snaps += 1
                        self._gain(i, SNAP, "snap", c.x, c.tip)
                        return
            return
        c.vy += GRAVITY * dt
        c.y += c.vy * dt
        for i in live:
            if hand_at(bodies[i], c.x, c.tip) or hand_at(bodies[i], c.x, c.tip - c.len / 2):
                c.gone = True
                self.smashes += 1
                self._gain(i, SMASH, "smash", c.x, c.tip)
                return
            if self.hurt[i] <= 0 and struck(bodies[i], c.x, c.tip):
                c.gone = True
                self._hit(i, "hit", c.x, c.tip)
                return
        if c.tip >= FLOOR:
            c.gone = True
            self._event("land", c.x, FLOOR)
            for i in live:
                nose = bodies[i].get("nose")
                if nose and abs(nose[0] - c.x) <= NEAR and self.hurt[i] <= 0:
                    self.near += 1
                    self.scores[i] += NEAR_POINTS
                    self._event("near", c.x, FLOOR - 14, player=i, points=NEAR_POINTS)

    # ---- the caretaker's snow -------------------------------------------------
    def _snow(self, dt, bodies):
        s = self.snow
        if s is None:
            self.next_snow -= dt
            if self.next_snow <= 0 and not self.thaw and self.left > THAW + SNOW_WARN + 1.0:
                lo, hi = self.span
                heads = [bodies[i]["nose"][0] for i in range(self.n)
                         if self.alive(i) and bodies[i].get("nose")]
                aim = self.rng.choice(heads) if heads else (lo + hi) / 2      # he aims at somebody
                x = max(lo - 10, min(hi + 10 - SNOW_W, aim - SNOW_W / 2 + self.rng.uniform(-14, 14)))
                self.snow = {"x": x, "t": 0.0, "state": "warn"}
                self.next_snow = self.rng.uniform(*SNOW_EVERY)
                self.messages.append(("snow", {}))
                self._event("snow_warn", x + SNOW_W / 2, EAVE)
            return
        s["t"] += dt
        if s["state"] == "warn" and s["t"] >= SNOW_WARN:
            s["state"], s["t"] = "lie", 0.0
            self._event("snow_land", s["x"] + SNOW_W / 2, FLOOR)
            for i in range(self.n):
                nose = bodies[i].get("nose") if self.alive(i) else None
                if nose and s["x"] <= nose[0] <= s["x"] + SNOW_W and self.hurt[i] <= 0:
                    self.buried += 1
                    self._hit(i, "buried", nose[0], nose[1])
        elif s["state"] == "lie" and s["t"] >= SNOW_LIE:
            self.snow = None

    # ---- the tick -------------------------------------------------------------
    def update(self, dt, bodies=None):
        """bodies: one dict of joints per player, {} for a player not seen."""
        bodies = list(bodies or [])
        bodies += [{}] * (self.n - len(bodies))
        self.events, self.messages = [], []
        if self.done:
            return
        self.t += dt
        if self.phase == "READY":
            if self.t >= READY:
                self.phase, self.t = "PLAY", 0.0
                self.messages.append(("go", {}))
            return
        if self.phase == "END":
            if self.t >= END_CARD:
                self.done = True
            return

        self.left = max(0.0, ROUND * (self.winter + 1) - self.t)
        self.sun = max(0.0, self.sun - dt)
        self.cheer_cd = max(0.0, self.cheer_cd - dt)
        for i in range(self.n):
            self.hurt[i] = max(0.0, self.hurt[i] - dt)
        if not self.thaw and self.left <= THAW:
            self.thaw = True
            self.messages.append(("thaw", {}))
            self._event("thaw", W / 2, 60)
            for c in self.icicles:                       # everything hanging lets go, one after another
                if c.state == "grow":
                    c.full = max(c.len, TOUCH_LEN + 2.0)

        level = self._level()
        self.next -= dt
        if self.next <= 0 and self.left > 1.2:
            self._spawn(bodies)
            gap = max(0.3, GAP[0] + (GAP[1] - GAP[0]) * level)
            self.next = gap * (THAW_GAP if self.thaw else 1.0) * self.rng.uniform(0.8, 1.2)
            self.next /= 1.0 + 0.5 * (self.n - 1)        # two players: half as many again
        grow_s = max(0.9, GROW[0] + (GROW[1] - GROW[0]) * level) * (0.6 if self.thaw else 1.0)
        for c in self.icicles:
            self._icicle(c, dt, bodies, grow_s)
            if self.phase != "PLAY":
                return
        self.icicles = [c for c in self.icicles if not c.gone]
        self._snow(dt, bodies)
        if self.phase == "PLAY" and self.left <= 0:
            self._spring()

    def result(self):
        return {"score": self.score, "by": list(self.scores), "rank": rank_for(max(self.scores)),
                "details": {"snapped": self.snaps, "smashed": self.smashes, "hits": self.hits,
                            "near": self.near, "buried": self.buried, "streak": self.best_streak,
                            "spring": self.won, "winters": self.winter, "hats": list(self.lives), "cheers": self.cheers}}
