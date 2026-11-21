"""Rīta rosme: the rules. No drawing, no engine: plain numbers in, plain numbers out.

Half past six, a courtyard between panel houses, a radio on a windowsill. The
radio calls morning exercises and everybody in reach of the camera does them.

  * The radio calls an exercise, then counts it for a few seconds.
  * Every repetition pays. Reaching the norm pays extra and gets a TEICAMI!
  * Hard exercises and gentle ones alternate, and one in the middle is a rest
    (stand on one leg, or stand still and breathe).
  * The last one is the free programme: anything you do counts. Then the next
    programme starts, with norms 40% higher than the one before. There is no last
    programme.
  * Doing less than half of a norm earns a remark from the radio (the very first
    exercise is forgiven). Three remarks and the radio sends you home: that is the
    only way a round ends.
  * Once a round the radio crackles in the middle of an exercise: STOP! Whoever
    stands still until it comes back gets a bonus for discipline.
  * The people watching are the courtyard. The livelier they are, the more
    every repetition is worth, up to double.

What a player did arrives once a tick as a dict:
  {"fired": {"LEC", "SASIT", ...},   moves that happened this tick
   "lean": -1..1, "one_leg": 0..1, "still": 0..1}
A missing player is an empty dict.

`flow`, if given, is the engine's difficulty dial: .level 0..1, .hit(), .miss().
"""
import random

READY = 2.5              # seconds before the first call
CALL = 1.8               # the radio names the exercise, nothing counts yet
WORK = 6.0               # seconds an exercise is counted
FREE = 7.0               # the free programme at the end
END_CARD = 3.5
SLOTS = 7                # exercises before the free programme
REP, NORM_BONUS, FREE_REP = 10, 30, 5
REMARKS = 3              # this many remarks and the radio sends you home
SLACK = 0.5              # less than this share of the norm earns a remark
HARDER = 0.4             # every programme's norms are this much higher than the first one's
FREEZE_S = 2.6           # the radio crackles: stand still this long...
FREEZE_GRACE = 0.7       # ...after this long to notice
FREEZE_BONUS = 40
FREEZE_AT = (1.8, 3.4)   # how far into an exercise it happens
LEAN = 0.4               # how far a lean has to go to count
HOLD_ON = 0.5            # level at which a held pose counts as held
REP_GAP = 0.18           # the same move cannot count twice within this

# key: (kind, norm). kind: "reps" counts fires of the move, "sway" counts leans from
# side to side, "hold" counts seconds a pose is kept (the norm is seconds).
EXERCISES = {
    "AUGSA":   ("reps", 5),      # both hands up, and down again
    "SASIT":   ("reps", 8),      # clap
    "SVERIES": ("sway", 6),      # lean left, lean right
    "LEC":     ("reps", 6),      # jump
    "TUPIES":  ("reps", 4),      # squat
    "SKRIEN":  ("reps", 14),     # run on the spot, a rep is a step
    "SPER":    ("reps", 6),      # kick
    "VICINI":  ("reps", 6),      # flap both arms
    "STARKIS": ("hold", 4),      # stand on one leg
    "MIERA":   ("hold", 4),      # stand still and breathe
}
WARM = ("AUGSA", "SASIT", "SVERIES")
HARD = ("LEC", "TUPIES", "SKRIEN", "SPER", "VICINI")
REST = ("STARKIS", "MIERA")
RANKS = [(0, "r0"), (300, "r1"), (600, "r2"), (900, "r3"), (1200, "r4")]


def rank_for(score):
    key = RANKS[0][1]
    for limit, k in RANKS:
        if score >= limit:
            key = k
    return key


def programme(rng):
    """Seven exercises: a warm-up first, then hard and gentle in turn, with the
    rest in the middle. Nothing comes twice."""
    warm, hard = list(WARM), list(HARD)
    rng.shuffle(warm)
    rng.shuffle(hard)
    return [warm[0], hard[0], warm[1], hard[1], rng.choice(REST), hard[2], hard[3]]


class Round:
    def __init__(self, seed=0, rng=None, flow=None, players=1):
        self.rng = rng or random.Random(seed)
        self.flow = flow
        self.n = players
        self.round_no = 0          # programmes finished
        self.remarks = 0
        self._programme()
        self.frozen = [True] * players             # still standing still, during a crackle
        self.froze = [0] * players                 # crackles stood through
        self._work_t = 0.0
        self.phase = "READY"       # READY -> CALL -> WORK -> ... -> FREE -> END, then self.done
        self.t = 0.0
        self.slot = -1             # index into order; SLOTS is the free programme
        self.key = ""              # the exercise now
        self.norm = 0
        self.done = False
        self.scores = [0] * players
        self.reps = [0.0] * players            # this exercise; seconds for a hold
        self.made = [False] * players          # reached the norm this exercise
        self.norms = [0] * players             # norms reached in the round
        self.total_reps = [0] * players
        self._side = [0] * players             # last side of a sway
        self._last = [dict() for _ in range(players)]    # move -> seconds since it last counted
        self.yard = 0.0            # how lively the courtyard is, 0..1, eased
        self.events = []           # (kind, player, info) this tick
        self.messages = []

    def _programme(self):
        self.order = programme(self.rng)
        # the crackle comes in one of the lively exercises, never the first and never the rest
        self.freeze_slot = self.rng.choice([i for i in range(1, SLOTS) if self.order[i] in HARD])
        self.freeze_at = self.rng.uniform(*FREEZE_AT)

    @property
    def score(self):
        return sum(self.scores)

    @property
    def mult(self):
        """The courtyard joins in: up to double."""
        return 1.0 + self.yard

    @property
    def left(self):
        span = {"CALL": CALL, "WORK": WORK, "FREE": FREE, "FREEZE": WORK}.get(self.phase, 0.0)
        return max(0.0, span - (self._work_t if self.phase == "FREEZE" else self.t))

    def _level(self):
        return self.flow.level if self.flow is not None else 0.4

    # ---- phases -----------------------------------------------------------
    def _call(self):
        self.slot += 1
        self.t = 0.0
        self.reps = [0.0] * self.n
        self.made = [False] * self.n
        self._side = [0] * self.n
        if self.slot >= SLOTS:
            self.phase, self.key, self.norm = "FREE", "BRIVA", 0
            self.messages.append(("free", {}))
            return
        self.phase, self.key = "CALL", self.order[self.slot]
        kind, norm = EXERCISES[self.key]
        scale = 0.7 + 0.6 * self._level()                    # a beginner's norm is 70%, a regular's 130%
        scale *= 1.0 + HARDER * self.round_no                # and every programme asks for more
        self.norm = max(2, round(norm * scale)) if kind != "hold" else norm
        self.messages.append(("call", {"key": self.key}))

    def _close(self):
        """An exercise is over: tell the dial how it went."""
        if self.flow:
            if any(self.made):
                self.flow.hit()
            elif all(r < self.norm / 2 for r in self.reps):
                self.flow.miss()
        first = self.round_no == 0 and self.slot == 0        # the first exercise of the morning is forgiven
        if not first and all(r < self.norm * SLACK for r in self.reps):
            self.remarks += 1
            self.messages.append(("remark", {"n": self.remarks, "of": REMARKS}))
            if self.remarks >= REMARKS:
                self.phase, self.t = "END", 0.0
                self.messages.append(("end", {"out": True}))
                return
        self._call()

    def _rep(self, i, n=1.0):
        """Player i did n repetitions of the exercise."""
        before = int(self.reps[i])
        self.reps[i] += n
        whole = int(self.reps[i]) - before
        if whole <= 0:
            return
        gain = int(REP * whole * self.mult)
        self.scores[i] += gain
        self.total_reps[i] += whole
        self.events.append(("rep", i, {"n": int(self.reps[i]), "points": gain}))
        if not self.made[i] and self.reps[i] >= self.norm:
            self.made[i] = True
            self.norms[i] += 1
            self.scores[i] += NORM_BONUS
            self.events.append(("norm", i, {"points": NORM_BONUS}))

    def _count(self, i, p, dt):
        kind = EXERCISES[self.key][0]
        fired = p.get("fired", ())
        last = self._last[i]
        if kind == "reps":
            if self.key in fired and last.get(self.key, 9.0) >= REP_GAP:
                last[self.key] = 0.0
                self._rep(i)
        elif kind == "sway":
            lean = p.get("lean", 0.0)
            side = -1 if lean <= -LEAN else 1 if lean >= LEAN else 0
            if side and side != self._side[i]:
                self._side[i] = side
                self._rep(i)
        elif kind == "hold":
            level = p.get("one_leg" if self.key == "STARKIS" else "still", 0.0)
            if level >= HOLD_ON:
                self._rep(i, dt)

    # ---- the tick -----------------------------------------------------------
    def update(self, dt, players=None, yard=0.0):
        """players: one dict per player. yard: how lively the people watching are, 0..1."""
        players = list(players or [])
        players += [{}] * (self.n - len(players))
        self.events, self.messages = [], []
        if self.done:
            return
        self.t += dt
        self.yard += (max(0.0, min(1.0, yard)) - self.yard) * min(1.0, dt * 2.0)
        for last in self._last:
            for k in last:
                last[k] += dt
        if self.phase == "READY":
            if self.t >= READY:
                self._call()
        elif self.phase == "CALL":
            if self.t >= CALL:
                self.phase, self.t = "WORK", 0.0
                self.messages.append(("go", {"key": self.key}))
        elif self.phase == "WORK":
            for i, p in enumerate(players):
                if p:
                    self._count(i, p, dt)
            if self.slot == self.freeze_slot and self.t >= self.freeze_at:
                self.freeze_slot = -1
                self._work_t, self.phase, self.t = self.t, "FREEZE", 0.0
                self.frozen = [bool(p) for p in players]
                self.messages.append(("freeze", {}))
            elif self.t >= WORK:
                self._close()
        elif self.phase == "FREEZE":
            if self.t >= FREEZE_GRACE:
                for i, p in enumerate(players):
                    if self.frozen[i] and p.get("still", 0.0) < HOLD_ON:
                        self.frozen[i] = False
                        self.events.append(("moved", i, {}))
            if self.t >= FREEZE_S:
                for i in range(self.n):
                    if self.frozen[i]:
                        self.froze[i] += 1
                        self.scores[i] += FREEZE_BONUS
                        self.events.append(("froze", i, {"points": FREEZE_BONUS}))
                self.phase, self.t = "WORK", self._work_t
                self.messages.append(("go", {"key": self.key, "again": True}))
        elif self.phase == "FREE":
            for i, p in enumerate(players):
                last = self._last[i]
                for move in p.get("fired", ()):
                    if last.get(move, 9.0) >= REP_GAP:
                        last[move] = 0.0
                        gain = int(FREE_REP * self.mult)
                        self.reps[i] += 1
                        self.scores[i] += gain
                        self.total_reps[i] += 1
                        self.events.append(("rep", i, {"n": int(self.reps[i]), "points": gain}))
            if self.t >= FREE:
                self.round_no += 1                           # the next programme, straight away
                self._programme()
                self.slot = -1
                self.messages.append(("round", {"n": self.round_no + 1}))
                self._call()
        elif self.phase == "END":
            if self.t >= END_CARD:
                self.done = True

    def result(self):
        return {"score": self.score, "by": list(self.scores), "rank": rank_for(max(self.scores)),
                "details": {"programmes": self.round_no, "remarks": self.remarks, "reps": list(self.total_reps), "norms": list(self.norms), "froze": list(self.froze),
                            "programme": list(self.order)}}
