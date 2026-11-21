"""Baravika: game rules, with no engine, camera or drawing-library imports.

The engine adapter (or preview.py) feeds update() three levels per frame and
renders the list of draw commands that draw() returns.

Inputs to update(dt, inputs):
    lane       -1, 0 or 1   (JOSLA: left, middle, right)
    squat      0..1         (TUPIES depth level)
    hands_low  0..1         (ABAS_ROKAS: both wrists near the ankles)

Draw commands use a virtual 320x180 screen. Layer "lo" is the 8-bit backdrop,
layer "hd" is drawn above it at full resolution.
    {"op": "rect",   "layer", "x", "y", "w", "h", "color"}
    {"op": "sprite", "layer", "name", "x", "y", "h", "flip", "alpha"}
        x, y is the bottom-centre anchor, h the height in virtual pixels
    {"op": "text",   "layer", "text", "x", "y", "size", "color", "align"}
"""
import math
import random

W, H = 320, 180
HOR, FOOT = 58, 158          # horizon and foot line, virtual pixels
LANE_W = 78

# ---- tuning: every number here is a starting value ----
ROUND_S = 60.0               # one day in the forest. Days follow each other while the norm is met
NEED, NEED_STEP = 6, 6       # good mushrooms to pick on the first day, and how many more every day after
DAY_BONUS = 20
DAY_FASTER = 0.18            # the forest goes by this much faster every day
SPEED = 0.2                  # forest scroll, z units per second
SPAWN_Z = 1.2
ROW_GAP_S = 2.2
PICK_NEAR, PICK_FAR = -0.08, 0.26
SQUAT_PICK = 0.45            # depth needed for a pick
SQUAT_LAZY = 0.20
BASKET_CAP = 30
FULL_BONUS = 20
CHEER_GAP = 15.0             # seconds between two mushroom rains called by a cheering crowd
SEAL_AT = 20                 # this many points in the basket become jars in the cellar, safe from a fly agaric
POINTS = {"baravika": 10, "gailenes": 6, "milzis": 50}
ITEMS = {"baravika": 1, "gailenes": 3}
TRIP_S = 5.0
OMITE_ARRIVE_S = 1.0
OMITE_EVERY = (3, 5)         # she goes for every 3rd to 5th good mushroom
HAUL_HOLD_S = 1.2            # hold the giant this long before standing up
HAUL_LET_GO = 0.30           # squat depth below this counts as standing up
GIANT_WAIT_S = 8.0
END_CARD_S = 5.0

P = dict(
    balsam=(30, 26, 28), daugava=(36, 54, 79), tram=(63, 111, 168),
    carmine=(158, 43, 53), brick=(200, 85, 61), amber=(226, 163, 58),
    verdigris=(95, 168, 143), concrete=(142, 140, 132), plaster=(239, 230, 207),
    moss=(70, 132, 112), mossdark=(46, 96, 86), night=(24, 38, 60),
)

GOOD = ("baravika", "gailenes")
JUNK = ("zabaks", "kasete", "santims")


def scale_at(z):
    return 1.0 / (1.0 + 2.5 * max(z, -0.2))


def project(lane, z):
    s = scale_at(z)
    return W / 2 + lane * LANE_W * s, HOR + (FOOT - HOR) * s, s


def format_score(points):
    """Score is stored in tenths of a jar. 45 -> '4,5 burkas'."""
    whole, tenth = divmod(int(points), 10)
    num = f"{whole},{tenth}" if tenth else f"{whole}"
    return f"{num} burka" if (tenth == 0 and whole % 10 == 1 and whole % 100 != 11) else f"{num} burkas"


class Rules:
    def __init__(self, seed=0, record=0, best=0, texts=None):
        self.rng = random.Random(seed)
        self.record, self.best = record, best
        self.texts = texts          # callable: texts(key, **fields) -> str
        self.t = 0.0
        self.scroll = 0.0
        self.phase = "play"          # play, end, done
        self.end_t = 0.0
        self.items = []              # things growing on the path
        self.next_row = 1.0
        self.score = 0
        self.basket = 0              # mushrooms in the basket
        self.basket_points = 0       # what a fly agaric would cost
        self.sealed = 0              # points already put away as jars
        self.cheer_cd = 5.0          # seconds until the crowd can call the next mushroom rain
        self.cheers = 0
        self.watchers = 0            # people standing behind the player (set by the adapter)
        self.rain = False            # the next row is three good mushrooms
        self.has_giant = False
        self.counts = {"baravika": 0, "gailenes": 0, "musmire": 0, "tarpaina": 0}
        self.found = []              # junk from the moss, in order
        self.omite_taken = 0
        self.lane = 0
        self.depth = 0.0
        self.prev_depth = 0.0
        self.peak = 0.0
        self.trip = 0.0
        self.msgs = []               # floating messages
        self.sounds = []             # sound names fired this frame
        self.events = []             # what happened this frame and where, for effects
        self.omite = None
        self.good_until_omite = self.rng.randint(*OMITE_EVERY)
        self.moose = None
        self.moose_times = sorted([self.rng.uniform(15, 26), self.rng.uniform(40, 52)])
        self.giant_time = self.rng.uniform(28, 40)
        self.giant_done = False
        self.day = 0                 # days behind us with the norm met
        self.day_start = 0.0
        self.day_picked = 0          # good mushrooms picked today
        self.haul = None             # {"item", "grab_depth", "progress"}
        self.freeze = 0.0

    # ---- helpers ----
    def T(self, key, **kw):
        return self.texts(key, **kw) if self.texts else key

    def say(self, key, x=None, y=70, color="plaster", life=1.6, **kw):
        self.msgs.append({"text": self.T(key, **kw), "x": W / 2 if x is None else x,
                          "y": y, "color": color, "life": life, "age": 0.0})

    def sfx(self, name):
        self.sounds.append(name)

    def event(self, kind, x=W / 2, y=FOOT, **kw):
        """Note something for the adapter's effects. Changes nothing in the game."""
        self.events.append(dict(kind=kind, x=x, y=y, **kw))

    @property
    def eff_lane(self):
        return -self.lane if self.trip > 0 else self.lane

    @property
    def finished(self):
        return self.phase == "done"

    def result(self):
        return {"score": self.score, "details": {
            "baravikas": self.counts["baravika"], "gailenes": self.counts["gailenes"],
            "musmires": self.counts["musmire"], "tarpainas": self.counts["tarpaina"],
            "milzis": self.has_giant, "dienas": self.day, "atrasts": list(self.found),
            "omite": self.score + 10, "printed": format_score(self.score)}}

    # ---- the people watching ----
    @property
    def cheer_ready(self):
        return self.phase == "play" and self.cheer_cd <= 0 and self.day_left > 12

    def cheer(self):
        """The crowd behind the player cheered: a warm rain, and the next row
        has a good mushroom in every lane."""
        if not self.cheer_ready:
            return False
        self.cheer_cd = CHEER_GAP
        self.cheers += 1
        self.rain = True
        self.say("lietus", y=52, color="verdigris", life=2.0)
        self.sfx("klik")
        return True

    @property
    def day_left(self):
        return max(0.0, self.day_start + ROUND_S - self.t)

    @property
    def need(self):
        """Good mushrooms to pick today."""
        return NEED + NEED_STEP * self.day

    @property
    def pace(self):
        return 1.0 + DAY_FASTER * min(6, self.day)

    def _next_day(self):
        """Dusk with the norm met: the basket goes to the cellar and tomorrow the walk is faster.
        There is no last day. The trip ends on the evening the norm is not met."""
        self.day += 1
        self.day_start = self.t
        self.day_picked = 0
        self.score += DAY_BONUS
        self.sealed += self.basket_points
        self.basket = self.basket_points = 0
        self.giant_done = False
        self.giant_time = self.t + self.rng.uniform(25, 40)
        self.moose_times = sorted([self.t + self.rng.uniform(12, 24), self.t + self.rng.uniform(40, 52)])
        self.say("jauna_diena", y=60, color="amber", life=2.4)
        self.sfx("fanfara")
        self.event("day", W / 2, 60)

    # ---- spawning ----
    def spawn_row(self):
        r = self.rng
        lanes = [-1, 0, 1]
        r.shuffle(lanes)
        if not self.giant_done and self.t >= self.giant_time:
            self.giant_done = True
            self.items.append(self._item("milzis", lanes[0]))
            return
        if self.rain:
            self.rain = False
            for lane, kind in zip(lanes, ("baravika", "gailenes", "baravika")):
                self.items.append(self._item(kind, lane))
            return
        roll = r.random()
        if roll < 0.36:
            kind = "baravika"
        elif roll < 0.62:
            kind = "gailenes"
        elif roll < 0.80:
            kind = "musmire"
        elif roll < 0.89:
            kind = "tarpaina"
        else:
            kind = r.choice(JUNK)
        self.items.append(self._item(kind, lanes[0]))
        # sometimes a fly agaric grows right beside a good one
        if kind in GOOD and r.random() < 0.3:
            self.items.append(self._item("musmire", lanes[1]))

    def _item(self, kind, lane):
        return {"kind": kind, "lane": lane, "z": SPAWN_Z, "age": 0.0, "state": "grow",
                "omite": False}

    # ---- update ----
    def update(self, dt, inputs):
        self.sounds = []
        self.events = []
        if self.phase == "done":
            return
        for m in self.msgs:
            m["age"] += dt
        self.msgs = [m for m in self.msgs if m["age"] < m["life"]]
        if self.phase == "end":
            self.end_t += dt
            if self.end_t >= END_CARD_S:
                self.phase = "done"
            return

        self.lane = max(-1, min(1, int(inputs.get("lane", 0))))
        self.prev_depth = self.depth
        self.depth = max(0.0, min(1.0, float(inputs.get("squat", 0.0))))
        hands = float(inputs.get("hands_low", 0.0))

        self.t += dt
        self.trip = max(0.0, self.trip - dt)
        self.cheer_cd = max(0.0, self.cheer_cd - dt)

        giant = next((i for i in self.items if i["kind"] == "milzis" and i["state"] == "grow"), None)
        frozen = giant is not None and giant["z"] <= 0.10
        if frozen:
            self.freeze += dt
            if self.freeze > GIANT_WAIT_S and not self.haul:
                giant["state"] = "gone"
                self.say("milzis_prom", color="concrete")
                self.event("giant_lost", *project(giant["lane"], giant["z"])[:2])
                frozen = False
        if not frozen:
            adv = SPEED * self.pace * dt
            self.scroll += adv
            for i in self.items:
                i["z"] -= adv
            self.next_row -= dt
            if self.next_row <= 0:
                self.spawn_row()
                self.next_row = ROW_GAP_S / self.pace
        for i in self.items:
            i["age"] += dt
        self._update_moose(dt, frozen)
        self._update_omite(dt)
        self._update_haul(dt, hands, giant if frozen else None)

        # squat events
        down = self.prev_depth < SQUAT_PICK <= self.depth
        if self.depth > SQUAT_LAZY:
            self.peak = max(self.peak, self.depth)
        elif self.depth < 0.1:
            if SQUAT_LAZY < self.peak < SQUAT_PICK:
                self.say("zemak", y=120, color="amber", life=1.0)
            self.peak = 0.0
        if down:
            self._pick(hands)

        self.items = [i for i in self.items
                      if not (i["state"] == "gone" or i["z"] < -0.16)]

        if self.basket >= BASKET_CAP:
            self.score += FULL_BONUS
            self.say("grozs_pilns", y=60, color="amber", life=3.0)
            self.sfx("fanfara")
            self.event("full", W / 2 + self.eff_lane * LANE_W, H - 20)
            self.sealed += self.basket_points           # a full basket goes straight to the cellar
            self.basket = self.basket_points = 0
        if self.day_left <= 0:
            if self.day_picked >= self.need:
                self._next_day()
            else:
                self._end()

    def _end(self):
        self.event("end")
        self.phase = "end"
        self.end_t = 0.0
        self.omite = None

    def _blocked(self, lane):
        return self.moose is not None and self.moose["lane"] == lane and self.moose["state"] != "leave"

    def _pick(self, hands):
        lane = self.eff_lane
        if self._blocked(lane):
            self.say("alnis", y=110, color="plaster", life=1.2)
            self.event("blocked", *project(lane, 0.14)[:2])
            return
        cands = [i for i in self.items if i["lane"] == lane and i["state"] == "grow"
                 and PICK_NEAR <= i["z"] <= PICK_FAR]
        if not cands:
            return
        it = min(cands, key=lambda i: abs(i["z"]))
        k = it["kind"]
        x, y, _ = project(it["lane"], it["z"])
        if k == "milzis":
            if hands < 0.5:
                self.say("abam_rokam", y=110, color="amber", life=1.2)
                self.event("one_hand", x, y)
            return                    # the grab itself is handled in _update_haul
        it["state"] = "gone"
        if self.omite and self.omite["item"] is it:
            self.omite["state"] = "beaten"
            self.say("omite_eh", x=min(max(self.omite["x"], 30), W - 30), y=96, color="concrete", life=1.2)
            self.event("omite_beaten", self.omite["x"], FOOT - 30)
        if k in GOOD:
            self.day_picked += 1
            self.score += POINTS[k]
            self.basket_points += POINTS[k]
            self.basket += ITEMS[k]
            self.counts[k] += 1
            self.say(k, x=x, y=y - 40, color="amber", life=1.0)
            self.sfx("plink3" if k == "gailenes" else "plink")
            self.event("pick", x, y, item=k, points=POINTS[k])
            if self.basket_points >= SEAL_AT:
                self.basket_points -= SEAL_AT
                self.sealed += SEAL_AT
                self.say("pagraba", y=84, color="verdigris", life=1.6, n=SEAL_AT // 10)
                self.sfx("klik")
                self.event("seal", x, y, n=SEAL_AT // 10)
        elif k == "musmire":
            self.counts["musmire"] += 1
            self.event("musmire", x, y, lost=self.basket_points, items=self.basket)
            self.score -= self.basket_points
            self.basket_points = 0
            self.basket = 0
            self.trip = TRIP_S
            self.say("musmire", y=64, color="plaster", life=2.4)
            self.sfx("bzzt")
        elif k == "tarpaina":
            self.counts["tarpaina"] += 1
            self.say("tarpaina", x=x, y=y - 40, color="concrete", life=1.2)
            self.sfx("plop")
            self.event("tarpaina", x, y)
        else:
            self.found.append(k)
            self.event("junk", x, y, item=k)
            self.say(k, x=x, y=y - 40, color="plaster", life=1.4)
            self.sfx("klik")

    def _update_haul(self, dt, hands, giant):
        """Grab the giant with a deep squat and both hands low, hold on while it
        works loose, then stand up. Standing too early drops it."""
        if self.haul:
            h = self.haul
            if self.depth >= HAUL_LET_GO:
                if hands >= 0.4 and h["progress"] < 1.0:
                    h["progress"] = min(1.0, h["progress"] + dt / HAUL_HOLD_S)
                    if h["progress"] >= 1.0:
                        self.sfx("grab")
                        self.event("giant_loose", *project(h["item"]["lane"], h["item"]["z"])[:2])
            elif h["progress"] >= 1.0:
                h["item"]["state"] = "gone"
                self.event("giant", *project(h["item"]["lane"], h["item"]["z"])[:2])
                self.haul = None
                self.has_giant = True
                self.score += POINTS["milzis"]
                self.say("milzis", y=64, color="amber", life=2.4)
                self.sfx("fanfara")
            else:
                self.event("giant_drop", *project(h["item"]["lane"], h["item"]["z"])[:2])
                self.haul = None
                self.say("lenam", y=110, color="plaster", life=1.2)
                self.sfx("plop")
        elif giant is not None and giant["lane"] == self.eff_lane and not self._blocked(giant["lane"]):
            if self.depth >= SQUAT_PICK and hands >= 0.5:
                self.haul = {"item": giant, "progress": 0.0}
                self.sfx("grab")
                self.event("giant_grab", *project(giant["lane"], giant["z"])[:2])

    def _update_moose(self, dt, frozen):
        if self.moose is None:
            if self.moose_times and self.t >= self.moose_times[0] and not frozen:
                self.moose_times.pop(0)
                lanes = [l for l in (-1, 0, 1)
                         if not any(i["kind"] == "milzis" and i["lane"] == l for i in self.items)]
                self.moose = {"lane": self.rng.choice(lanes), "state": "stand", "t": 0.0,
                              "stay": self.rng.uniform(5.0, 9.0)}
                self.sfx("alnis")
                self.event("moose", *project(self.moose["lane"], 0.14)[:2])
            return
        m = self.moose
        m["t"] += dt
        if m["state"] == "stand" and m["t"] > m["stay"]:
            m["state"], m["t"] = "leave", 0.0
        elif m["state"] == "leave" and m["t"] > 1.2:
            self.moose = None

    def _update_omite(self, dt):
        o = self.omite
        if o is None:
            for it in self.items:
                if (it["kind"] in GOOD and it["state"] == "grow" and not it["omite"]
                        and it["z"] <= PICK_FAR and not self._blocked(it["lane"])):
                    it["omite"] = True
                    self.good_until_omite -= 1
                    if self.good_until_omite <= 0:
                        self.good_until_omite = self.rng.randint(*OMITE_EVERY)
                        side = 1 if it["lane"] >= 0 else -1
                        self.omite = {"item": it, "state": "come", "t": 0.0, "side": side,
                                      "x": W / 2 + side * 190}
                    break
            return
        o["t"] += dt
        it = o["item"]
        tx = project(it["lane"], max(it["z"], 0.0))[0] + o["side"] * 22
        edge = W / 2 + o["side"] * 190
        if o["state"] == "come":
            f = min(1.0, o["t"] / OMITE_ARRIVE_S)
            o["x"] = edge + (tx - edge) * f
            if it["state"] != "grow":
                o["state"], o["t"] = "beaten", 0.0
            elif f >= 1.0:
                it["state"] = "gone"
                self.omite_taken += 1
                o["state"], o["t"] = "took", 0.0
                self.say("omite_ai", x=min(max(o["x"], 60), W - 60), y=88, color="plaster", life=1.6)
                self.event("omite_took", *project(it["lane"], max(it["z"], 0.0))[:2])
                self.sfx("ai")
        else:
            o["x"] += o["side"] * 150 * dt
            if o["t"] > 1.4:
                self.omite = None

    # ---- draw ----
    def draw(self):
        c = []
        trip = self.trip > 0
        sway = math.sin(self.t * 5.0) * 4 if trip else 0.0
        # sky and far forest wall
        c.append(_rect(0, 0, W, HOR + 6, "night"))
        c.append(_rect(0, HOR - 18, W, 24, "daugava"))
        for n in range(14):
            x = (n * 26 + 7) % W
            lean = sway * (1 if n % 2 else -1)
            col = ("amber", "brick", "carmine")[n % 3]
            c.append(_rect(x + lean, 0, 5 + n % 3, HOR + 4, col))
            c.append(_rect(x + lean, 10 + (n * 13) % 30, 5 + n % 3, 3, "balsam"))
        # moss
        c.append(_rect(0, HOR + 4, W, H - HOR - 4, "moss"))
        c.append(_rect(0, HOR + 4, W, 2, "mossdark"))
        for k in range(10):
            z = ((k / 10.0 - self.scroll / 1.6) % 1.0) * 1.6 - 0.15
            _, y, s = project(0, z)
            step = max(6, int(34 * s))
            off = (k * 11) % step
            for x in range(-step + off, W, step):
                c.append(_rect(x, y, max(2, int(9 * s)), max(1, int(2 * s)), "mossdark"))
        # near pines, either side of the path, moving with the walk
        for k in range(6):
            z = ((k / 6.0 - self.scroll / 1.8) % 1.0) * 1.8 - 0.1
            for side in (-1, 1):
                lane = side * (2.25 + 0.5 * ((k * 7 + (side > 0)) % 3))
                x, y, s = project(lane, z)
                w = max(2, int(16 * s))
                lean = sway * s * side
                c.append(_rect(x - w / 2 + lean, 0, w, y, ("brick", "amber")[k % 2]))
                c.append(_rect(x - w / 2 + lean, 0, max(1, w // 4), y, "carmine"))
                c.append(_rect(x - w / 2 - 2 * s, y - 2 * s, w + 4 * s, 3 * s, "mossdark"))
        # lane marker under the player
        px = W / 2 + self.eff_lane * LANE_W
        c.append(_rect(px - 30, FOOT + 4, 60, 2, "plaster"))

        # things on the path, far to near
        drawn = sorted(self.items, key=lambda i: -i["z"])
        for it in drawn:
            if it["state"] != "grow":
                continue
            x, y, s = project(it["lane"], it["z"])
            grow = min(1.0, it["age"] / 0.5)
            k = it["kind"]
            name, hgt = k, 52
            if k == "tarpaina":
                name = "tarpaina" if it["z"] < 0.55 else "baravika"
            elif k == "milzis":
                name, hgt = "baravika", 104
                if self.haul and self.haul["item"] is it:
                    y -= self.haul["progress"] * 10
                    x += math.sin(self.t * 30) * 1.2
            elif k == "gailenes":
                hgt = 36
            elif k in JUNK:
                hgt = 30
            near = PICK_NEAR <= it["z"] <= PICK_FAR
            c.append(_sprite(name, x, y + 2 * s, hgt * s * grow))
            if trip and k not in JUNK:
                c.append(_sprite("seja", x, y + 2 * s, hgt * s * grow))
            if near and it["lane"] == self.eff_lane and not self._blocked(it["lane"]):
                c.append(_rect(x - 16, y + 5, 32, 2, "amber", layer="hd"))
        if self.moose:
            m = self.moose
            x, y, s = project(m["lane"], 0.14)
            if m["state"] == "leave":
                x += m["t"] * 260 * (1 if m["lane"] >= 0 else -1)
            elif m["t"] < 0.8:
                x += (1 - m["t"] / 0.8) * 260 * (1 if m["lane"] >= 0 else -1)
            c.append(_sprite("alnis", x, y + 6, 92, flip=m["lane"] < 0))
        if self.omite:
            o = self.omite
            going = o["state"] != "come"
            c.append(_sprite("omite", o["x"], FOOT + 2, 84,
                             flip=(o["side"] > 0) != going))

        # the player's basket, lower when squatting
        by = H - 1 + self.depth * 8
        n = min(self.basket, 12)
        for q in range(n):
            bx = px - 22 + (q % 6) * 9
            c.append(_sprite("baravika" if q % 3 else "gailenes", bx, by - 20 - (q // 6) * 6, 16))
        if self.has_giant:
            c.append(_sprite("baravika", px, by - 20, 46))
        c.append(_sprite("grozs", px, by, 46))

        # trip tint
        if trip:
            c.append({"op": "rect", "layer": "hd", "x": 0, "y": 0, "w": W, "h": H,
                      "color": P["carmine"], "alpha": 40 + int(20 * math.sin(self.t * 9))})

        # HUD
        left = max(0, int(math.ceil(self.day_left)))
        c.append(_rect(0, 0, W, 13, "balsam", layer="hd"))
        c.append(_text(f"{self.T('hud_grozs')} {min(self.basket, BASKET_CAP)}/{BASKET_CAP}", 4, 2, 8, "plaster"))
        c.append(dict(_text(format_score(self.score).upper(), W / 2, 2, 8, "amber", "center"), id="score"))
        c.append(dict(_text(f"{self.T('hud_laiks')} {left}", W - 4, 2, 8,
                            "brick" if 0 < left <= 5 else "plaster", "right"), id="time"))
        c.append(_text(f"{self.T('hud_norma')} {self.day_picked}/{self.need}", W / 2, 15, 6,
                       "verdigris" if self.day_picked >= self.need else "plaster", "center"))
        if self.record:
            c.append(_text(f"{self.T('hud_rekords')} {format_score(self.record).upper()}",
                           W - 4, 15, 6, "concrete", "right"))
        if self.best:
            c.append(_text(f"{self.T('hud_tavs')} {format_score(self.best).upper()}",
                           4, 15, 6, "concrete"))
        if self.watchers and self.cheer_ready and int(self.t * 2) % 4:
            c.append(_text(self.T("crowd_hint"), W / 2, 23, 6, "plaster", "center"))
        if self.haul:
            c.append(_rect(W / 2 - 41, 30, 82, 8, "balsam", layer="hd"))
            c.append(_rect(W / 2 - 40, 31, 80 * self.haul["progress"], 6, "amber", layer="hd"))
            c.append(_text(self.T("celies" if self.haul["progress"] >= 1 else "turi"),
                           W / 2, 41, 8, "plaster", "center"))
        for m in self.msgs:
            c.append(_text(m["text"], m["x"], m["y"] - m["age"] * 8, 10, m["color"], "center"))

        if self.phase in ("end", "done"):
            c.append({"op": "rect", "layer": "hd", "x": 0, "y": 0, "w": W, "h": H,
                      "color": P["balsam"], "alpha": 215})
            c.append(_sprite("omite", 62, 172, 120))
            c.append(_text(self.T("beigas_tev", n=format_score(self.score).upper()),
                           200, 40, 12, "amber", "center"))
            if self.end_t > 1.2 or self.phase == "done":
                c.append(_text(self.T("beigas_omitei", n=format_score(self.score + 10).upper()),
                               200, 62, 12, "plaster", "center"))
            if (self.end_t > 2.2 or self.phase == "done") and self.found:
                names = ", ".join(self.T(k) for k in self.found[:4])
                c.append(_text(self.T("beigas_atrasts"), 200, 92, 8, "concrete", "center"))
                c.append(_text(names, 200, 104, 8, "plaster", "center"))
            if self.has_giant:
                c.append(_text(self.T("beigas_milzis"), 200, 124, 8, "amber", "center"))
        return c


def _rect(x, y, w, h, color, layer="lo"):
    return {"op": "rect", "layer": layer, "x": x, "y": y, "w": w, "h": h, "color": P[color]}


def _sprite(name, x, y, h, flip=False, alpha=255):
    return {"op": "sprite", "layer": "hd", "name": name, "x": x, "y": y, "h": h,
            "flip": flip, "alpha": alpha}


def _text(text, x, y, size, color, align="left"):
    return {"op": "text", "layer": "hd", "text": text, "x": x, "y": y, "size": size,
            "color": P[color], "align": align}
