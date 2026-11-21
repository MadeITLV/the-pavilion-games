"""Jumta balodis: rules only.

No camera, no drawing library, no files. The engine adapter (game.py) feeds
this the three actions each frame and reads back the state to draw.

World units are pixels of the 320x180 low-res canvas. x grows right, y grows
down. The pigeon stays at a fixed x and the city scrolls past it.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

RULES_VERSION = 2

W, H = 320, 180
PIGEON_X = 84.0
PIGEON_R = 7.0            # collision radius at normal weight
ROOF_Y = 150.0            # top of the foreground rooftops
YARD_Y = 176.0            # street level, visible in courtyard gaps
PX_PER_M = 10.0

# --- tuning: every number here is a starting value -------------------------
GRAVITY = 250.0           # px/s^2
FLAP_MIN, FLAP_MAX = 85.0, 170.0     # upward speed from a weak / full flap
GLIDE_FALL = 22.0         # fastest fall while arms are held out
GLIDE_ON = 0.5            # PLANE level that counts as gliding
MAX_FALL = 210.0
FAT_MAX = 10
FAT_GRAVITY = 0.055       # extra gravity per seed eaten
FAT_FLAP = 0.03           # flap lift lost per seed eaten
SPEED_START, SPEED_MAX = 58.0, 112.0
SPEED_PER_M = 0.045
GATE_GAP_START, GATE_GAP_MIN = 88.0, 54.0
GOAL_M = 540                # the golden rooster stands where Vecrīga ends: three districts
CLEAR_M = 14                # open sky before it
HOME_PTS, HAT_PTS = 150, 50 # for the bread delivered, and for arriving with the hat on
HOME_TIME = 3.5             # seconds the screen celebrates it
WIRE_DROPS = 2              # seeds shaken out by flying into the wires
WIRE_REST = 0.9             # seconds before the wires can catch the pigeon again
GULL_TAKES = 3              # seeds a gull steals from a pigeon that has some
GULL_ROOM = 34.0            # a gull meets the pigeon at least this far from any gate
GATE_SPACING = 150.0
GRACE_M = 12.0            # clear run before the first obstacle
ZONE_M = 180.0            # length of one district
SEED_PTS, CAR_PTS, LUCK_PTS = 10, 50, 25
SQUAT_REST = 0.8
CRASH_TIME = 2.2
CHEER_GAP = 10.0          # seconds between two gifts from a cheering crowd

ZONES = ("agenskalns", "tilts", "vecriga")


@dataclass
class Gate:
    x: float
    w: float
    top: float            # y of the chimney top (lower obstacle)
    wires: float          # y of the lowest thing hanging from the wires
    kind: str = "skurstenis"      # skurstenis | lukturis (bridge lamp)
    cat: bool = False
    sweep: bool = False
    laundry: int = 0      # which laundry sprite hangs from the wires
    passed: bool = False
    sweep_done: bool = False


@dataclass
class Seed:
    x: float
    y: float
    taken: bool = False


@dataclass
class Gull:
    x: float
    y: float
    vx: float


@dataclass
class Carpet:
    x: float              # window with the granny, drawn on a tall wall
    y: float
    t: float = 0.0        # time since last shake
    done: bool = False


@dataclass
class Car:
    x: float
    hit: bool = False


@dataclass
class Present:
    x: float
    y: float
    vy: float = 40.0


@dataclass
class Yard:
    x0: float
    x1: float


@dataclass
class Balodis:
    seed: int = 0
    record: int = 0
    best: int = 0

    y: float = 70.0
    vy: float = 0.0
    fat: int = 0
    luck: bool = False
    ushanka: bool = True
    safe: float = 0.0             # seconds of invulnerability left
    gliding: bool = False
    flap_t: float = 9.0           # seconds since the last flap, for the wing frame
    squat_rest: float = 0.0

    t: float = 0.0
    dist: float = 0.0             # px travelled
    speed: float = SPEED_START
    seeds: int = 0
    cars: int = 0
    bonus: int = 0
    started: bool = False
    state: str = "play"           # play | crash | done
    crash_t: float = 0.0
    crash_by: str = ""
    cheer_cd: float = 4.0         # seconds until the crowd can earn the next gift
    cheers: int = 0
    stolen: int = 0             # seeds taken by gulls
    wire_t: float = 0.0         # seconds until the wires can catch again
    tangles: int = 0            # times in the wires
    won: bool = False           # reached the rooster
    home_t: float = 0.0
    hat_home: bool = False      # arrived with the hat on
    roomy: float = 0.0          # extra pixels of gap in every gate: the adapter sets it from the dial

    gates: list = field(default_factory=list)
    seed_items: list = field(default_factory=list)
    gulls: list = field(default_factory=list)
    carpets: list = field(default_factory=list)
    cars_on_street: list = field(default_factory=list)
    presents: list = field(default_factory=list)
    yards: list = field(default_factory=list)
    events: list = field(default_factory=list)   # sound / effect cues for this frame
    popups: list = field(default_factory=list)   # [x, y, text_key or "+10", age]

    def __post_init__(self):
        self.rng = random.Random(self.seed)
        self._next_gate = W + GRACE_M * PX_PER_M
        self._gull_t = 6.0
        self._fill()

    # ---- read-only helpers ------------------------------------------------
    @property
    def metres(self) -> int:
        return int(self.dist / PX_PER_M)

    @property
    def score(self) -> int:
        return self.metres + self.seeds * SEED_PTS + self.bonus

    @property
    def finished(self) -> bool:
        return self.state == "done"

    @property
    def zone_index(self) -> int:
        return int(self.metres // ZONE_M)

    @property
    def zone(self) -> str:
        return ZONES[self.zone_index % len(ZONES)]

    @property
    def radius(self) -> float:
        return PIGEON_R + self.fat * 0.45

    def zone_at(self, world_px: float) -> str:
        return ZONES[int((world_px / PX_PER_M) // ZONE_M) % len(ZONES)]

    def floor_at(self, x: float) -> float:
        for yd in self.yards:
            if yd.x0 <= x <= yd.x1:
                return YARD_Y
        return ROOF_Y

    def details(self) -> dict:
        return {"seklinas": self.seeds, "metri": self.metres,
                "zigulis": self.cars, "rajons": self.zone,
                "iemesls": self.crash_by, "gailis": self.won, "vadi": self.tangles}

    # ---- the people watching ----------------------------------------------
    @property
    def cheer_ready(self) -> bool:
        return self.state == "play" and self.started and self.cheer_cd <= 0

    def cheer(self) -> bool:
        """The crowd behind the player cheered. A pigeon without its hat gets a
        new one; otherwise a row of seeds appears at the height it is flying."""
        if not self.cheer_ready:
            return False
        self.cheer_cd = CHEER_GAP
        self.cheers += 1
        if not self.ushanka:
            self.ushanka = True
            self.popups.append([PIGEON_X, self.y - 14, "CEPURE", 0.0])
        else:
            y = max(36.0, min(112.0, self.y))
            for i in range(5):
                x = W + 10.0 + i * 14.0
                in_gate = any(g.x - 12 < x < g.x + g.w + 12 and not (g.wires + 10 < y < g.top - 10)
                              for g in self.gates)
                if not in_gate:
                    self.seed_items.append(Seed(x, y))
            self.popups.append([PIGEON_X + 40, self.y - 14, "PUBLIKA", 0.0])
        self.events.append("publika")
        return True

    # ---- level generation -------------------------------------------------
    def _gap(self) -> float:
        k = min(1.0, self.metres / 500.0)
        return GATE_GAP_START + (GATE_GAP_MIN - GATE_GAP_START) * k + self.roomy

    def _fill(self):
        """Spawn everything up to one screen ahead of the right edge."""
        rng = self.rng
        while self._next_gate < W * 2:
            x = self._next_gate
            if abs(self.dist + x - GOAL_M * PX_PER_M) < CLEAR_M * PX_PER_M:     # open sky round the rooster
                self._next_gate = x + GATE_SPACING
                continue
            zone = self.zone_at(self.dist + x)
            gap = self._gap()
            centre = rng.uniform(46, 104)
            top = min(ROOF_Y - 14, centre + gap / 2)
            wires = max(10.0, top - gap)
            g = Gate(x=x, w=18, top=top, wires=wires)
            hard = min(1.0, self.metres / 400.0)
            if zone == "tilts":
                g.kind = "lukturis"
                g.w = 10
            else:
                roll = rng.random()
                if roll < 0.16 + 0.12 * hard:
                    g.cat = True
                elif roll < 0.34 + 0.12 * hard:
                    g.sweep = True
            g.laundry = rng.randrange(4) if rng.random() < 0.6 else -1
            self.gates.append(g)

            # seeds: one in the gap, a short trail after it
            self.seed_items.append(Seed(x + g.w / 2, (top + wires) / 2 + rng.uniform(-8, 8)))
            n = rng.choice((0, 1, 2, 3))
            ty = rng.uniform(40, 120)
            for i in range(n):
                self.seed_items.append(Seed(x + 50 + i * 16, ty + i * rng.uniform(-6, 6)))

            spacing = GATE_SPACING + rng.uniform(-14, 26)
            # courtyard with a freshly washed Zhiguli between some gates
            if zone != "tilts" and rng.random() < 0.45:
                a = x + g.w + 22
                b = a + rng.uniform(46, 70)
                if b < x + spacing - 20:
                    self.yards.append(Yard(a, b))
                    self.cars_on_street.append(Car((a + b) / 2))
            # granny with a carpet
            elif zone != "tilts" and rng.random() < 0.22 + 0.15 * hard:
                self.carpets.append(Carpet(x + spacing / 2, rng.uniform(96, 124)))
            self._next_gate = x + spacing

    # ---- one frame --------------------------------------------------------
    def update(self, dt: float, flap: float | None = None, glide: float = 0.0,
               squat: bool = False) -> None:
        """Advance by dt seconds.

        flap  : strength 0..1 if VICINI fired this frame, else None
        glide : current PLANE level, 0..1
        squat : True if TUPIES fired this frame
        """
        self.events.clear()
        self.t += dt
        self.flap_t += dt
        for p in self.popups:
            p[3] += dt
        self.popups[:] = [p for p in self.popups if p[3] < 1.0]

        if self.state == "done":
            return
        if self.won:
            self.home_t += dt                     # seconds since the rooster, for the picture
        if self.state == "crash":
            self.crash_t += dt
            self.vy = min(MAX_FALL, self.vy + GRAVITY * dt)
            self.y = min(self.floor_at(PIGEON_X) - 4, self.y + self.vy * dt)
            if self.crash_t >= CRASH_TIME:
                self.state = "done"
            return

        # --- pigeon ---
        if not self.started:
            # hover on the spot until the first flap, so nobody drops at SAKT
            if flap is None:
                self.y = 70.0 + 3.0 * __import__("math").sin(self.t * 4.0)
                return
            self.started = True
        weight = 1.0 + FAT_GRAVITY * self.fat
        if flap is not None:
            s = max(0.0, min(1.0, flap))
            lift = (FLAP_MIN + (FLAP_MAX - FLAP_MIN) * s) * (1.0 - FAT_FLAP * self.fat)
            self.vy = min(self.vy, 0.0) * 0.25 - lift
            self.flap_t = 0.0
            self.events.append("vicini")
        self.vy += GRAVITY * weight * dt
        self.gliding = glide >= GLIDE_ON and self.vy > 0
        if self.gliding:
            self.vy = min(self.vy, GLIDE_FALL * weight)
        self.vy = min(self.vy, MAX_FALL)
        self.y += self.vy * dt
        if self.y < 6:                        # the sky is soft, not deadly
            self.y, self.vy = 6.0, max(self.vy, 0.0)

        self.squat_rest = max(0.0, self.squat_rest - dt)
        self.cheer_cd = max(0.0, self.cheer_cd - dt)
        if squat and self.squat_rest == 0.0 and self.fat > 0:
            self.fat = max(0, self.fat - 3)
            self.presents.append(Present(PIGEON_X - 4, self.y + 6))
            self.squat_rest = SQUAT_REST
            self.events.append("davana")

        # --- scroll the city ---
        self.speed = min(SPEED_MAX, SPEED_START + SPEED_PER_M * self.metres)
        dx = self.speed * dt
        zone_before = self.zone_index
        self.dist += dx
        if self.metres >= GOAL_M and not self.won:
            # The rooster is a milestone, not the end: the bread is delivered and the
            # flight goes on, round the districts again and faster, for as long as it lasts.
            self.won = True
            self.hat_home = self.ushanka
            gift = HOME_PTS + (HAT_PTS if self.ushanka else 0)
            self.bonus += gift
            self.popups.append([PIGEON_X, self.y - 14, f"+{gift}", 0.0])
            self.events.append("majas")
        if self.zone_index != zone_before:
            self.events.append("rajons")
            if not self.ushanka:                  # every district has a hat shop
                self.ushanka = True
                self.popups.append([PIGEON_X, self.y - 14, "CEPURE", 0.0])
        self._next_gate -= dx
        for group in (self.gates, self.seed_items, self.carpets, self.cars_on_street,
                      self.presents):
            for o in group:
                o.x -= dx
        for yd in self.yards:
            yd.x0 -= dx
            yd.x1 -= dx
        for gl in self.gulls:
            gl.x += (gl.vx - self.speed) * dt

        # --- gulls want the bread ---
        self._gull_t -= dt
        if self._gull_t <= 0 and self.metres > 70 and abs(self.metres - GOAL_M) > 3 * CLEAR_M:
            hard = min(1.0, self.metres / 400.0)
            on_bridge = self.zone == "tilts"
            vx = -self.rng.uniform(35, 60)
            meet = (W + 20 - PIGEON_X) / (self.speed - vx)           # seconds until it reaches the pigeon
            crowded = any(g.x - self.speed * meet - GULL_ROOM < PIGEON_X < g.x + g.w - self.speed * meet + GULL_ROOM
                          for g in self.gates)
            if crowded:                                              # never a gull inside a gate: wait for open sky
                self._gull_t = 0.4
            else:
                self._gull_t = self.rng.uniform(4.5, 8.5) * (0.55 if on_bridge else 1.0) * (1.2 - 0.5 * hard)
                self.gulls.append(Gull(W + 20, max(16.0, min(130.0, self.y + self.rng.uniform(-10, 10))), vx))
                self.events.append("kaija")

        # --- presents fall ---
        for p in self.presents:
            p.vy += GRAVITY * dt
            p.y += p.vy * dt
        for p in list(self.presents):
            floor = self.floor_at(p.x)
            if p.y >= floor - 6:
                for c in self.cars_on_street:
                    if not c.hit and floor == YARD_Y and abs(c.x - p.x) < 20:
                        c.hit = True
                        self.cars += 1
                        self.bonus += CAR_PTS
                        self.popups.append([p.x, YARD_Y - 22, f"+{CAR_PTS}", 0.0])
                        self.events.append("zigulis")
                self.presents.remove(p)

        # --- seeds ---
        r = self.radius
        for s in self.seed_items:
            if not s.taken and abs(s.x - PIGEON_X) < r + 5 and abs(s.y - self.y) < r + 5:
                s.taken = True
                self.seeds += 1
                self.fat = min(FAT_MAX, self.fat + 1)
                self.popups.append([s.x, s.y - 8, f"+{SEED_PTS}", 0.0])
                self.events.append("seklina")

        # --- carpet dust ---
        for c in self.carpets:
            c.t += dt
            if not c.done and abs(c.x - PIGEON_X) < 26 and abs(c.y - self.y) < 34:
                c.done = True
                c.t = 0.0
                self.vy = -150.0 if self.y <= c.y else 110.0
                self.popups.append([PIGEON_X, self.y - 14, "PUH", 0.0])
                self.events.append("paklajs")

        # --- chimney sweep luck, and counting gates ---
        for g in self.gates:
            if g.sweep and not g.sweep_done and abs(g.x + g.w / 2 - PIGEON_X) < 10 \
                    and 0 < g.top - 20 - self.y < 24:
                g.sweep_done = True
                if not self.luck:
                    self.luck = True
                    self.bonus += LUCK_PTS
                    self.popups.append([PIGEON_X, self.y - 14, "LAIME", 0.0])
                    self.events.append("laime")
            if not g.passed and g.x + g.w < PIGEON_X - r:
                g.passed = True

        # --- collisions ---
        self.safe = max(0.0, self.safe - dt)
        self.wire_t = max(0.0, self.wire_t - dt)
        if self.safe == 0.0:
            hit = self._hit()
            if hit:
                self._on_hit(hit)

        # --- tidy and extend ---
        self.gates[:] = [g for g in self.gates if g.x > -60]
        self.seed_items[:] = [s for s in self.seed_items if s.x > -20 and not s.taken]
        self.gulls[:] = [g for g in self.gulls if g.x > -40]
        self.carpets[:] = [c for c in self.carpets if c.x > -60]
        self.cars_on_street[:] = [c for c in self.cars_on_street if c.x > -60]
        self.yards[:] = [yd for yd in self.yards if yd.x1 > -20]
        self._fill()

    def _hit(self) -> str:
        r = self.radius - 1.5       # a little forgiving
        px, py = PIGEON_X, self.y
        if py + r >= self.floor_at(px):
            return "jumts"
        for g in self.gates:
            if g.x - r < px < g.x + g.w + r:
                top = g.top - (20 if g.sweep else 0) - (11 if g.cat else 0)
                # sweep and cat stand on the chimney; the sweep is tall but thin
                if g.sweep:
                    if py + r > g.top or (py + r > g.top - 20 and abs(px - (g.x + g.w / 2)) < 5 + r * 0.3):
                        return "skurstenis"
                elif py + r > top:
                    return "kakis" if g.cat else g.kind
                if py - r < g.wires and self.wire_t == 0.0:
                    return "vadi"
        for gl in self.gulls:
            if abs(gl.x - px) < r + 6 and abs(gl.y - py) < r + 3:
                return "kaija"
        return ""

    def _on_hit(self, what: str) -> None:
        if what == "kaija" and self.fat > 0:
            # Gulls want the bread, not the pigeon. One that reaches a pigeon with
            # seeds in it takes up to three of them and leaves. Only an empty
            # pigeon gets the beak.
            took = min(GULL_TAKES, self.fat)
            self.fat -= took
            self.seeds = max(0, self.seeds - took)
            self.stolen += took
            gl = min(self.gulls, key=lambda q: abs(q.x - PIGEON_X) + abs(q.y - self.y))
            self.gulls.remove(gl)
            self.safe = 0.8
            self.vy += 50.0
            self.popups.append([PIGEON_X, self.y - 14, "ZAGLE", 0.0])
            self.events.append("zagle")
            return
        if what == "vadi":
            # A flap is a big move and a camera reads its size roughly, so too high is
            # the easiest mistake there is. The wires never end a flight: they throw the
            # pigeon back down and shake a couple of seeds out of it.
            dropped = min(WIRE_DROPS, self.fat)
            self.fat -= dropped
            self.seeds = max(0, self.seeds - dropped)
            self.tangles += 1
            self.wire_t = WIRE_REST
            self.vy = 70.0
            self.popups.append([PIGEON_X, self.y + 10, "VADI", 0.0])
            self.events.append("vadi")
            return
        if self.luck or self.ushanka:
            # The first knock only costs the hat, so nobody is out in the first
            # seconds. A chimney sweep's luck is spent before the hat is.
            lucky = self.luck
            if lucky:
                self.luck = False
            else:
                self.ushanka = False
            self.safe = 1.6
            self.vy = -120.0
            if what == "jumts":
                self.y = self.floor_at(PIGEON_X) - self.radius - 2
            self.popups.append([PIGEON_X, self.y - 14, "PALAIMEJAS" if lucky else "USANKA", 0.0])
            self.events.append("cepure")
            return
        self.state = "crash"
        self.crash_by = what
        self.crash_t = 0.0
        self.vy = -90.0
        self.events.append("bliks")
