"""Mikriņš: the rules. No drawing, no engine: plain numbers in, plain numbers out.

Riga, the nineties. You drive a route minibus, the mikriņš, down a cobbled street.
It stops for nobody: people at the kerb jump in if you pass close enough.

  * Hold your hands up like a steering wheel and turn it. That is the whole control.
    The minibus goes where the wheel points and stays there while you hold it: wheel
    straight is the middle of the street, wheel right is the right kerb. (Steering by
    position, not by rate, so the delay of a camera cannot make it weave.)
  * People wave at the right kerb. Pass along the kerb and they are in: a fare each,
    and a run of pickups without a miss pays more. A driver who is doing well (two
    pickups in a row) starts seeing people at the far kerb too, across the rails: they
    pay more, and the whole street is in between.
  * Potholes shake a passenger out. Cars and trams cost a hubcap. There are three;
    with none left the next crash ends the shift.
  * Squeezing past a car by a hair pays a little.
  * Every minute comes the last stop: every passenger delivered pays, and so does
    every hubcap still on. Then the next run starts at once, faster than the one before.
    There is no last run: the shift goes on until the minibus is wrecked.

The street is measured across from -1 (left kerb) to 1 (right kerb), and ahead in z:
0 is the minibus, things come in at SPAWN_Z and z falls as the street goes by.

`flow`, if given, is the engine's difficulty dial: .level 0..1, .hit(), .miss().
"""
import random

READY, END_CARD = 3.0, 4.0
SHIFT = 60.0                       # seconds from one last stop to the next: a run of the route
RUN_FASTER = 0.45                  # every run is this much faster than the first
SPAWN_Z = 3.2
BUS_HALF = 0.15                    # half the minibus's width, as drawn and as the driver should think
BUS_HIT = 0.115                    # half the width that really crashes: a scrape is forgiven
TURN = 1.8                         # street widths per second, the fastest it moves across
REACH = 1.3                        # the wheel at 1/REACH of full lock already reaches the kerb
FOLLOW = 8.0                       # how eagerly it goes to where the wheel points, 1/s
EDGE = 0.86                        # how far out the minibus's middle can go
KERB = 0.55                        # this far right (or further) and people at the kerb get in
WARM_UP = 7.0                      # seconds with nothing but people and one pothole
HUBCAPS = 3
FARE, FARE_STEP, FARE_MAX = 20, 5, 40      # a pickup; each one in a row pays more, up to this
FAR_FROM, FAR_FARE = 14.0, 20      # after this many seconds some wait across the street and pay this much more
NEAR, NEAR_GAP = 5, 0.09           # passing a car this close pays a little
DELIVER, HUBCAP_POINTS = 10, 50    # at the last stop: per passenger, per hubcap
CHEER_GAP, GREEN_S = 14.0, 4.0     # the people watching call a green wave: this long with no traffic
STUN = 0.5                         # seconds the wheel is loose after a crash

# kind: (half width, length ahead, how fast it drives away from us as a share of our speed)
THINGS = {
    "BEDRE":    (0.13, 0.05, 0.0),       # a pothole
    "ZIGULIS":  (0.15, 0.22, 0.40),      # a slow car
    "TRAMVAJS": (0.17, 0.80, 0.40),      # a tram on its rails, as slow as the cars so the gaps stay open
    "LAUDIS":   (0.00, 0.00, 0.0),       # people waving at the kerb
}
LANES = (-0.55, -0.12, 0.30, 0.72)  # where traffic drives: the rails, two lanes, the kerb lane
RAILS = LANES[0]                   # where the tram runs
CLEAR_Z = 1.3                      # traffic this close together ahead never takes more than two lanes
RANKS = [(0, "r0"), (300, "r1"), (900, "r2"), (1800, "r3"), (3000, "r4")]


def rank_for(score):
    key = RANKS[0][1]
    for limit, k in RANKS:
        if score >= limit:
            key = k
    return key


class Thing:
    def __init__(self, kind, x, z, n=1):
        self.kind, self.x, self.z = kind, x, z
        self.half, self.len, self.away = THINGS[kind]
        self.n = n                 # how many people wait here
        self.side = -1 if x < 0 else 1     # which kerb, for people
        self.hit = False
        self.done = False
        self.gap = 9.0             # the closest we passed, edge to edge
        self.paint = 0             # which colour of car, for the picture
        self.aside = 0.0           # seconds since it pulled over for a green wave (0: it has not)

    @property
    def tail(self):
        return self.z + self.len


class Round:
    def __init__(self, seed=0, rng=None, flow=None):
        self.rng = rng or random.Random(seed)
        self.flow = flow
        self.phase = "READY"       # READY -> DRIVE -> END, then self.done
        self.t = 0.0
        self.drive = 0.0           # seconds driven
        self.dist = 0.0            # street gone by, for the picture
        self.done = False
        self.won = False           # finished at least one run of the route
        self.runs = 0              # last stops reached
        self.delivered = 0
        self.x = 0.0               # the minibus across the street
        self.steer = 0.0
        self.stun = 0.0
        self.things = []
        self.next_in = 1.0         # seconds to the next thing
        self.next_stop = 2.0       # seconds to the next people
        self.last_side = 1         # the kerb the last people stood at: never the far one twice running
        self.potholes = 0
        self.score = 0
        self.aboard = 0
        self.carried = 0           # everybody who ever got in
        self.missed = 0
        self.far_seen = False
        self.far = 0               # of those, how many from across the street
        self.streak = 0
        self.best_streak = 0
        self.hubcaps = HUBCAPS
        self.crashes = 0
        self.bumps = 0
        self.green = 0.0           # seconds of green wave left
        self.cheer_t = 0.0
        self.helped = 0
        self.events = []           # (kind, x, info) this tick
        self.messages = []

    # ---- numbers the picture needs -------------------------------------------
    @property
    def left(self):
        """Seconds to the next last stop."""
        return max(0.0, SHIFT * (self.runs + 1) - self.drive)

    @property
    def cheer_ready(self):
        return self.phase == "DRIVE" and self.cheer_t <= 0 and self.left > GREEN_S

    def _level(self):
        return self.flow.level if self.flow is not None else 0.4

    def speed(self):
        """Street lengths per second. It picks up through the first run, and more with every run after."""
        runs = self.drive / SHIFT
        return (0.82 + 0.45 * self._level()) * (1.0 + 0.3 * min(1.0, runs) + RUN_FASTER * max(0.0, min(5.0, runs - 1.0)))

    # ---- what comes down the street ----------------------------------------------
    def _in_the_way(self, people_z, th, th_z, side=1):
        """Would th (now at th_z) be at that kerb just when the people at people_z go by?"""
        if th.x * side < 0.42:
            return False
        v = 1.0 - th.away                                        # its speed toward us, in ours
        when = people_z                                          # in street lengths of our driving
        return (th_z - 0.14) / v - 0.6 <= when <= (th_z + th.len + 0.14) / v + 0.6

    def _spawn(self):
        lv = self._level()
        busy = [t for t in self.things if t.z > SPAWN_Z - 1.0 and t.kind != "LAUDIS"]
        if self.drive < WARM_UP:
            if self.potholes == 0 and self.drive > 3.0:
                self.potholes += 1
                self.things.append(Thing("BEDRE", self.rng.uniform(-0.2, 0.3), SPAWN_Z))
            self.next_in = 1.0
            return
        near = {t.x for t in self.things if t.kind in ("ZIGULIS", "TRAMVAJS") and t.z > SPAWN_Z - CLEAR_Z}
        free = [x for x in LANES if x not in near]
        roll = self.rng.random()
        waiting = [t for t in self.things if t.kind == "LAUDIS" and not t.done]
        if roll < 0.45 or len(near) >= 2:
            th = Thing("BEDRE", self.rng.uniform(-0.8, 0.85), SPAWN_Z)
            for p in waiting:
                if self._in_the_way(p.z, th, SPAWN_Z, p.side):
                    th.x -= 0.5 * p.side                         # not right where people get in
                    break
            self.things.append(th)
        elif (roll < 0.85 or RAILS not in free
              or any(p.side < 0 and self._in_the_way(p.z, Thing("TRAMVAJS", RAILS, 0), SPAWN_Z, -1) for p in waiting)):
            lanes = [x for x in free if x != RAILS]
            x = self.rng.choice(lanes + [LANES[3]] * (LANES[3] in lanes))     # the kerb lane is where they dawdle
            th = Thing("ZIGULIS", x, SPAWN_Z)
            th.paint = int(self.drive * 3)
            if any(self._in_the_way(p.z, th, SPAWN_Z, p.side) for p in waiting):
                th.x = self.rng.choice([l for l in lanes if l != LANES[3]] or [LANES[1]])
            self.things.append(th)
        else:
            self.things.append(Thing("TRAMVAJS", RAILS, SPAWN_Z))
        self.next_in = self.rng.uniform(1.0, 1.7) * (1.25 - 0.55 * lv) * max(0.4, 1.0 - 0.15 * self.runs)     # busier every run

    def _people(self):
        far = self.drive >= FAR_FROM and self.last_side > 0 and self.streak >= 2 and self.rng.random() < 0.4 + 0.25 * self._level()
        side = -1 if far else 1
        if any(self._in_the_way(SPAWN_Z, t, t.z, side) for t in self.things if t.kind != "LAUDIS" and not t.done):
            self.next_stop = 0.35                                # something will be at the kerb then: a bit later
            return
        n = self.rng.choice((1, 1, 2, 3))
        if far and self.last_side == 1 and not self.far_seen:
            self.far_seen = True
            self.messages.append(("far", {}))                    # the first time, the screen says what it is
        self.last_side = side
        self.things.append(Thing("LAUDIS", 1.0 * side, SPAWN_Z, n))
        self.next_stop = self.rng.uniform(3.2, 5.0) * (1.15 - 0.3 * self._level())

    def _crash(self, th):
        th.hit = True
        self.streak = 0
        self.stun = STUN
        if self.flow:
            self.flow.miss()
        if th.kind == "BEDRE":
            self.bumps += 1
            lost = 1 if self.aboard > 0 else 0
            self.aboard -= lost
            self.events.append(("bump", th.x, {"lost": lost}))
            return
        self.crashes += 1
        self.x += (0.12 if self.x >= th.x else -0.12)            # shoved aside
        free = self.crashes == 1 and self.drive < 20.0           # the first one early on is a warning
        if free:
            self.events.append(("crash", th.x, {"kind": th.kind, "free": True, "hubcaps": self.hubcaps}))
        elif self.hubcaps > 0:
            self.hubcaps -= 1
            self.events.append(("crash", th.x, {"kind": th.kind, "free": False, "hubcaps": self.hubcaps}))
        else:
            self.events.append(("wreck", th.x, {"kind": th.kind}))
            self._end()

    def _pass(self, th):
        """th has gone by behind us."""
        th.done = True
        if th.kind == "LAUDIS":
            if self.x * th.side >= KERB and self.stun <= 0:
                self.streak += 1
                self.best_streak = max(self.best_streak, self.streak)
                fare = (min(FARE_MAX, FARE + FARE_STEP * (self.streak - 1)) + FAR_FARE * (th.side < 0)) * th.n
                self.far += th.n * (th.side < 0)
                self.aboard += th.n
                self.carried += th.n
                self.score += fare
                if self.flow:
                    self.flow.hit()
                self.events.append(("pickup", th.x, {"n": th.n, "points": fare, "streak": self.streak,
                                                    "aboard": self.aboard}))
            else:
                self.streak = 0
                self.missed += th.n
                self.events.append(("left_behind", th.x, {"n": th.n}))
        elif th.kind != "BEDRE" and not th.hit and th.gap <= NEAR_GAP:
            self.score += NEAR
            self.events.append(("near", th.x, {"points": NEAR}))

    def _last_stop(self):
        """The end of the route: everybody out, paid, and straight off on the next run, faster.
        The shift has no end of its own. It ends when the minibus does."""
        bonus = DELIVER * self.aboard + HUBCAP_POINTS * self.hubcaps
        self.score += bonus
        self.delivered += self.aboard
        self.runs += 1
        self.won = True
        self.messages.append(("last_stop", {"points": bonus, "aboard": self.aboard, "hubcaps": self.hubcaps,
                                            "runs": self.runs}))
        self.aboard = 0

    def _end(self):
        self.phase, self.t = "END", 0.0
        self.messages.append(("wreck", {"aboard": self.aboard}))

    def cheer(self):
        """The people watching call a green wave: the traffic ahead turns off for a while."""
        if not self.cheer_ready:
            return False
        self.cheer_t = CHEER_GAP
        self.green = GREEN_S
        self.helped += 1
        for th in self.things:
            if th.kind in ("ZIGULIS", "TRAMVAJS") and th.z > 0.6:
                th.done = th.hit = True                           # they pull over; the picture slides them out
                th.aside = 0.001
        self.messages.append(("green", {}))
        return True

    # ---- the tick --------------------------------------------------------------
    def update(self, dt, steer=0.0, hands=True):
        """steer: -1 hard left to 1 hard right. hands: False while no wheel is held
        (the same as a straight wheel: the minibus goes back to the middle)."""
        self.events, self.messages = [], []
        if self.done:
            return
        self.t += dt
        self.stun = max(0.0, self.stun - dt)
        self.cheer_t = max(0.0, self.cheer_t - dt)
        self.green = max(0.0, self.green - dt)
        self.steer = max(-1.0, min(1.0, steer)) if hands else 0.0
        if self.phase != "END":
            grip = 0.3 if self.stun > 0 else 1.0
            target = max(-1.0, min(1.0, self.steer * REACH)) * EDGE
            step = max(-TURN, min(TURN, (target - self.x) * FOLLOW)) * grip * dt
            self.x = max(-EDGE, min(EDGE, self.x + step))
        if self.phase == "READY":
            if self.t >= READY:
                self.phase, self.t = "DRIVE", 0.0
                self.messages.append(("go", {}))
            return
        if self.phase == "END":
            if self.t >= END_CARD:
                self.done = True
            return

        self.drive += dt
        v = self.speed()
        self.dist += v * dt
        calm = self.left < SPAWN_Z / v + 0.5                     # nothing new right before the last stop
        self.next_in -= dt
        self.next_stop -= dt
        if self.next_in <= 0 and not calm:
            if self.green > 0:
                self.next_in = 0.5
            else:
                self._spawn()
        if self.next_stop <= 0 and not calm:
            self._people()
        for th in self.things:
            th.z -= v * (1.0 - th.away) * dt
            if th.aside:
                th.aside += dt
            if th.done:
                continue
            if th.kind != "LAUDIS" and th.z <= 0.14 and th.tail >= -0.14:
                gap = abs(self.x - th.x) - BUS_HIT - th.half
                th.gap = min(th.gap, gap)
                if gap < 0 and not th.hit:
                    self._crash(th)
                    if self.phase != "DRIVE":
                        return
            if th.tail < -0.14:
                self._pass(th)
        self.things = [th for th in self.things if th.tail > -0.6]
        if self.left <= 0:
            self._last_stop()

    def result(self):
        return {"score": self.score, "rank": rank_for(self.score),
                "details": {"carried": self.carried, "delivered": self.delivered, "runs": self.runs,
                            "far": self.far,
                            "missed": self.missed, "crashes": self.crashes, "potholes": self.bumps,
                            "hubcaps": self.hubcaps, "best_streak": self.best_streak, "last_stop": self.won,
                            "helped": self.helped}}


def driver(r, care=1.0):
    """Where a sensible driver would steer right now, -1..1. Used by the tests and the bot.
    It keeps to the kerb lane for the fares and takes the nearest clear lane round traffic."""
    ahead = [t for t in r.things if not t.done and t.kind != "LAUDIS" and t.tail > -0.2
             and t.z < (0.75 + 0.35 * care) * (1.0 - t.away)]   # only what is about to arrive

    def clear(x, things):
        return all(abs(x - t.x) >= BUS_HALF + t.half + 0.04 for t in things)
    people = min((t for t in r.things if t.kind == "LAUDIS" and not t.done), key=lambda t: t.z, default=None)
    home = -0.8 if people is not None and people.side < 0 and people.z < 1.1 + 0.5 * care else LANES[3]
    spots = sorted(LANES + (r.x, home), key=lambda x: abs(x - home))
    v = r.speed()

    def crossing(x, things):
        """Can the minibus get from where it is to x without meeting one of these on the way over?"""
        for t in things:
            if not min(r.x, x) < t.x < max(r.x, x):
                continue
            closing = v * (1.0 - t.away)
            reach = (abs(t.x - r.x) - t.half - BUS_HALF) / TURN       # when we get to its lane, and when we are past it
            past = (abs(t.x - r.x) + t.half + BUS_HALF) / TURN
            if (t.z - 0.14) / closing < past + 0.12 and (t.tail + 0.14) / closing > reach - 0.12:
                return False
        return True
    every = [t for t in r.things if not t.done and t.kind != "LAUDIS" and t.tail > -0.2]
    cars = [t for t in ahead if t.kind != "BEDRE"]
    want = next((x for x in spots if clear(x, ahead) and crossing(x, every)), None)
    if want is None:                                              # potholes everywhere: at least miss the cars
        want = next((x for x in spots if clear(x, cars) and crossing(x, [t for t in every if t.kind != "BEDRE"])), r.x)
    return max(-1.0, min(1.0, want / (EDGE * REACH)))
