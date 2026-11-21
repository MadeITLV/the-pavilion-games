"""Goda sardze: the rules, with no engine, camera or drawing in them.

The honour guard at the Freedom Monument. An officer calls a pose, the guard
takes it and then stands like stone while tourists, a child and a pigeon do
their best. The game is about not moving, which no other game here asks for.

The engine wrapper feeds `Round.update(dt, pose, motion, cheer)` once a tick:
  pose    dict of levels 0..1: hands_up, arms_out, squat, salute, and lean -1..1
  motion  how much the body is moving right now: 0 like stone, MOVE_LIMIT is "you moved"
  cheer   True on a tick when the people watching start cheering (hands up, jumping)

`flow`, if given, is the engine's difficulty dial: .level 0..1, .hit(), .miss().

All numbers are starting values to be tuned on a real body.
"""
import random

POSTS = 8                # commands in one watch. Watch follows watch until the stars are gone
WATCH_HARDER = 0.35      # every watch after the first: this much further along "easiest to hardest"
REACH_MIN = 1.3          # however far along, never less than this to take a pose
STARS = 3                # lives: the three stars the monument holds up
READY = 2.2              # seconds before the first command
REST = 1.6               # seconds of BRĪVI between two commands
REACH = (3.4, 2.2)       # seconds allowed to take the pose: first post, last post
HOLD = (2.6, 4.6)        # seconds to stand still: first post, last post
SETTLE = 0.45            # after the pose is taken, this long to stop swaying before it counts
POSE_IN = 0.20           # the pose must be seen this long to count as taken
POSE_OUT = 0.35          # and may flicker out this long while holding
MOVE_LIMIT = 1.2         # motion above this is "you moved"
MOVE_TIME = 0.22         # for this long
STONE = 0.45             # average motion under this during a hold: stood like stone
END_CARD = 3.2           # seconds the last line stays up

REACH_POINTS, SPEED_POINTS = 40, 60
HOLD_POINTS, STREAK_STEP, STONE_POINTS = 100, 25, 50
CHANGE_POINTS, STAR_POINTS = 200, 100
PAIR_POINTS = 50         # two guards: each gets this when both hold the same post
CROWD_POINTS = 60        # for a hold the real people in front of the screen tried to break

POSES = ("MIERA", "ROKAS_AUGSA", "ROKAS_SANOS", "TUPIENS", "SVERIES_L", "SVERIES_R", "SALUTS", "STARKIS")
WOBBLE = 1.6             # on one leg everybody sways: the stork pose forgives this much more motion
TOURIST_LINES = ("T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8")
RANKS = [(0, "r0"), (700, "r1"), (1500, "r2"), (2300, "r3"), (2900, "r4")]


def in_pose(name, p):
    """Is the body in this pose? p is the dict of levels."""
    up, out, squat = p.get("hands_up", 0.0), p.get("arms_out", 0.0), p.get("squat", 0.0)
    lean, salute, leg = p.get("lean", 0.0), p.get("salute", 0.0), p.get("one_leg", 0.0)
    if name == "MIERA":
        return up < 0.3 and out < 0.3 and squat < 0.25 and abs(lean) < 0.3 and salute < 0.5 and leg < 0.5
    if name == "STARKIS":
        return leg >= 0.5 and squat < 0.45
    if name == "ROKAS_AUGSA":
        return up >= 0.6 and squat < 0.45
    if name == "ROKAS_SANOS":
        return out >= 0.6 and squat < 0.45
    if name == "TUPIENS":
        return squat >= 0.45
    if name == "SVERIES_L":
        return lean <= -0.4
    if name == "SVERIES_R":
        return lean >= 0.4
    if name == "SALUTS":
        return salute >= 0.7 and up < 0.5 and squat < 0.45
    raise KeyError(name)


def rank_for(score):
    key = RANKS[0][1]
    for limit, k in RANKS:
        if score >= limit:
            key = k
    return key


class Round:
    def __init__(self, seed=0, rng=None, flow=None, order=None):
        self.rng = rng or random.Random(seed)
        self.flow = flow
        self.heckled = False       # the real crowd cheered during this hold
        self.crowd_wins = 0        # holds kept in spite of them
        self.phase = "READY"       # READY, CALL, HOLD, REST, END, then self.done
        self.t = 0.0               # seconds inside the current phase
        self.clock = 0.0
        self.post = 0              # commands called so far
        self.pose = "MIERA"        # the pose being asked for (or last asked)
        self.stars = STARS
        self.score = 0
        self.streak = 0            # holds completed in a row
        self.best_streak = 0
        self.held = 0              # holds completed
        self.stone = 0             # of them, stood like stone
        self.done = False
        self.won = False           # changed the guard at least once
        self.watch = 0             # watches stood to the end

        self.reach_left = 0.0
        self.hold_left = 0.0
        self.hold_len = 0.0
        self.settle = 0.0
        self.in_t = 0.0            # seconds the pose has been seen
        self.out_t = 0.0           # seconds the pose has been lost during a hold
        self.move_t = 0.0          # seconds of continuous motion over the limit
        self.motion = 0.0          # smoothed motion, for the meter
        self.motion_sum = 0.0
        self.motion_n = 0
        self.fail = ""             # why the last post was lost: moved, broke, late
        self.messages = []         # (key, fields) raised this tick
        self.sounds = []           # sound keys raised this tick
        self.crowd = []            # distractions of this hold: dicts kind, at, line, side, on
        self.flash = 0.0           # > 0 while a camera flash is fading
        self.laugh = 0.0           # > 0 while the crowd laughs at a failed post
        self.order = list(order) if order else self._order()
        self.paced = False         # True: somebody else (a Pair) gives the next command
        self.last_ok = False       # the last post was held to the end

    # ---- helpers ----------------------------------------------------------
    def _order(self):
        """The poses of this round. Starts easy, never the same twice in a row,
        the squat (the tiring one) comes once, in the second half, and so does
        the stork, standing on one leg."""
        rng = self.rng
        rest = [p for p in POSES if p not in ("MIERA", "TUPIENS", "STARKIS")]
        while True:
            out = ["MIERA", rng.choice(["ROKAS_AUGSA", "ROKAS_SANOS"])]
            out += [rng.choice(rest + ["MIERA"]) for _ in range(POSTS - 2)]
            hard = rng.sample(range(POSTS // 2, POSTS), 2)
            out[hard[0]], out[hard[1]] = "TUPIENS", "STARKIS"
            if all(out[i] != out[i - 1] for i in range(1, POSTS)) and max(out.count(p) for p in POSES) <= 2:
                return out

    def _frac(self):
        """0 at the easiest, 1 at the hardest: later posts are harder, and the
        engine's dial moves the whole round toward what this player manages."""
        f = (self.post_in_watch - 1) / max(1, POSTS - 1)
        if self.flow is not None:
            f = max(0.0, min(1.0, 0.6 * f + 0.6 * self.flow.level))
        return min(3.0, f + WATCH_HARDER * self.watch)

    def _say(self, key, **fields):
        self.messages.append((key, fields))

    @property
    def hold_progress(self):
        return 0.0 if self.hold_len <= 0 else 1.0 - self.hold_left / self.hold_len

    @property
    def ready_for_call(self):
        return self.phase == "REST" and self.t >= REST

    def result(self):
        return {"score": self.score, "rank": rank_for(self.score),
                "details": {"held": self.held, "stone": self.stone, "stars": self.stars,
                            "streak": self.best_streak, "changed": self.won, "watches": self.watch, "crowd": self.crowd_wins}}

    # ---- phases -----------------------------------------------------------
    @property
    def post_in_watch(self):
        return self.post - POSTS * self.watch

    def _call(self):
        if self.post >= len(self.order):                 # a new watch: a new order of poses
            more = self._order()
            if more[0] == self.order[-1]:                # never the same pose twice running
                more[0], more[1] = more[1], more[0]
            self.order += more
        self.pose = self.order[self.post]
        self.post += 1
        self.phase, self.t = "CALL", 0.0
        lo, hi = REACH
        self.reach_left = max(REACH_MIN, lo + (hi - lo) * self._frac())
        self.in_t = 0.0
        self.crowd = []
        self.sounds.append("call")

    def _start_hold(self):
        took = self.t
        gain = REACH_POINTS + int(SPEED_POINTS * max(0.0, 1.0 - took / self.reach_left))
        self.score += gain
        self.phase, self.t = "HOLD", 0.0
        lo, hi = HOLD
        self.hold_len = self.hold_left = lo + (hi - lo) * self._frac()
        self.settle = SETTLE
        self.out_t = self.move_t = 0.0
        self.heckled = False
        self.motion_sum, self.motion_n = 0.0, 0
        self._say("reached")
        self.sounds.append("reached")
        self._crowd()

    def _crowd(self):
        """Who turns up to test the guard during this hold. Pure theatre: the
        rules only care whether the guard moves."""
        rng = self.rng
        n = 1 if self.post <= 2 else 2 if self.post <= 5 else 3
        kinds = ["turists", "balodis", "berns", "zibspuldze"]
        rng.shuffle(kinds)
        lines = list(TOURIST_LINES)
        rng.shuffle(lines)
        for i, kind in enumerate(kinds[:n]):
            at = SETTLE + 0.3 + (self.hold_len - 1.3) * (i + rng.random() * 0.8) / n
            self.crowd.append({"kind": kind, "at": at, "line": lines[i], "side": rng.choice((-1, 1)),
                               "on": False})

    def _lose(self, why):
        self.fail = why
        self.last_ok = False
        self.stars -= 1
        self.streak = 0
        self.laugh = 1.4
        if self.flow:
            self.flow.miss()
        self._say(why)
        self.sounds.append("fail")
        if self.stars <= 0:
            self.phase, self.t = "END", 0.0
            self._say("out")
            self.sounds.append("out")
        else:
            self._rest()

    def _rest(self):
        if self.post_in_watch >= POSTS and self.stars > 0:
            # The guard changes: paid for the watch and for every star still up. Then the
            # next watch begins, with longer holds and less time to take a pose. There is
            # no last watch: the round ends when the third star falls.
            self.won = True
            self.watch += 1
            bonus = CHANGE_POINTS + STAR_POINTS * self.stars
            self.score += bonus
            self._say("change")
            self._say("bonus", n=STAR_POINTS * self.stars)
            self.sounds.append("change")
        self.phase, self.t = "REST", 0.0

    def _finish_hold(self):
        self.held += 1
        self.last_ok = True
        self.streak += 1
        self.best_streak = max(self.best_streak, self.streak)
        gain = HOLD_POINTS + STREAK_STEP * (self.streak - 1)
        mean = self.motion_sum / max(1, self.motion_n)
        stone = mean <= STONE
        if stone:
            self.stone += 1
            gain += STONE_POINTS
        if self.heckled:
            self.crowd_wins += 1
            gain += CROWD_POINTS
            self._say("crowd", n=CROWD_POINTS)
        if self.flow:
            gain = int(gain * (1.0 + 0.5 * self.flow.level) / 5) * 5      # a harder round pays more
            self.flow.hit()
        self.score += gain
        self._say("stone" if stone else "held", n=gain)
        self.fail = ""
        self.sounds.append("held")
        self._rest()

    # ---- the tick -----------------------------------------------------------
    def update(self, dt, pose=None, motion=0.0, cheer=False):
        pose = pose or {}
        self.messages, self.sounds = [], []
        if self.done:
            return
        self.t += dt
        self.clock += dt
        self.flash = max(0.0, self.flash - dt)
        self.laugh = max(0.0, self.laugh - dt)
        self.motion += (motion - self.motion) * min(1.0, dt * 10)
        ok = in_pose(self.pose, pose)

        if self.phase == "READY":
            if self.t >= READY:
                self._call()
        elif self.phase == "CALL":
            self.in_t = self.in_t + dt if ok else 0.0
            if self.in_t >= POSE_IN:
                self._start_hold()
            elif self.t >= self.reach_left:
                self._lose("late")
        elif self.phase == "HOLD":
            self.settle = max(0.0, self.settle - dt)
            self.hold_left -= dt
            for c in self.crowd:
                if not c["on"] and self.t >= c["at"]:
                    c["on"] = True
                    self.sounds.append(c["kind"])
                    if c["kind"] == "zibspuldze":
                        self.flash = 0.35
            if cheer and not self.heckled:
                self.heckled = True
                self._say("heckle")
            self.out_t = 0.0 if ok else self.out_t + dt
            if self.settle <= 0:
                self.motion_sum += motion
                self.motion_n += 1
                limit = MOVE_LIMIT * (WOBBLE if self.pose == "STARKIS" else 1.0) * max(0.6, 1.0 - 0.08 * self.watch)     # a stricter sergeant every watch
                self.move_t = self.move_t + dt if motion > limit else 0.0
            if self.out_t >= POSE_OUT:
                self._lose("broke")
            elif self.move_t >= MOVE_TIME:
                self._lose("moved")
            elif self.hold_left <= 0:
                self._finish_hold()
        elif self.phase == "REST":
            if self.t >= REST and not self.paced:
                self._call()
        elif self.phase == "END":
            if self.t >= END_CARD:
                self.done = True


class Pair:
    """Two guards, one on each side of the monument, as the real ones stand.
    Both get the same commands at the same moment. Each has their own stars
    and score; a post that both hold pays both a bonus. A guard who runs out
    of stars is dismissed and the other one finishes the watch alone."""

    def __init__(self, seed=0, rng=None):
        rng = rng or random.Random(seed)
        a = Round(rng=rng)
        b = Round(rng=rng, order=a.order)
        b.order = a.order          # one list: when a new watch adds poses, both guards get the same ones
        a.paced = b.paced = True
        self.rounds = [a, b]
        self.together = 0          # posts both guards held
        self._paid = 0

    @property
    def done(self):
        return all(r.done for r in self.rounds)

    @property
    def lead(self):
        """The round that still has commands coming, for the officer and the crowd."""
        return next((r for r in self.rounds if r.phase != "END"), self.rounds[0])

    def update(self, dt, bodies, cheer=False):
        """bodies: [(pose, motion), (pose, motion)]."""
        a, b = self.rounds
        for r, (pose, motion) in zip(self.rounds, bodies):
            r.update(dt, pose, motion, cheer)
        settled = all(r.phase in ("REST", "END") for r in self.rounds)
        if settled and a.post == b.post and a.post > self._paid:
            self._paid = a.post
            if a.last_ok and b.last_ok:
                self.together += 1
                for r in self.rounds:
                    r.score += PAIR_POINTS
                    r.messages.append(("pair", {"n": PAIR_POINTS}))
        live = [r for r in self.rounds if r.phase != "END"]
        if live and all(r.ready_for_call for r in live):
            for r in live:
                r._call()

    def result(self):
        by = [r.score for r in self.rounds]
        return {"score": sum(by), "by": by,
                "details": {"together": self.together, "held": [r.held for r in self.rounds],
                            "stars": [r.stars for r in self.rounds],
                            "changed": [r.won for r in self.rounds]}}
