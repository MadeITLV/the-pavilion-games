"""The canal going about its evening behind the ducks. Nothing here touches the
water lanes the ducks swim in, beyond a few glints of light:

  * the scenery is digitized photos (tools/digitize_canal.py): fons_foto.png is
    the banks with the sky and the canal left clear, udens.png the water, which
    drifts slowly to the right with the flow
  * clouds drifting behind the far houses
  * windows in the photographed houses lighting up and going dark, one with a
    TV's blue flicker
  * glints on the water, warm under the far wall where the windows reflect
  * now and then a cyclist on the far embankment, behind the railing
  * a gull on the far wall (a digitized photo) that sometimes takes off and
    glides over the rooftops, and another passing high now and then

Its own random stream, never ctx.rng: seeded rounds stay identical.
"""
import math
import random

import pygame

W = 320
SKY_H = 14                 # rows of sky painted behind the far houses
HOUSES = (2, 16)           # rows where the photographed houses' windows can be
WATER_Y = 38               # udens.png's top row
FLOW = 2.5                 # lo pixels a second the water drifts
WALL_TOP = 26              # the far embankment wall's top edge
WATER = (40, 148)          # the canal, top and bottom rows
GLINTS = 34


def _mix(a, b, f):
    return tuple(round(x + (y - x) * f) for x, y in zip(a, b))


class CanalLife:
    def __init__(self, ctx):
        self.ctx = ctx
        self.pal = pal = ctx.pal
        self.rng = r = random.Random()
        self.t = 0.0
        self.backdrop = None
        self.windows = []
        self.lit = {}
        self.window_wait = 1.0
        self.tv = None
        self.clouds = [self._cloud(r.uniform(-40, W)) for _ in range(4)]
        self.glints = [self._glint(True) for _ in range(GLINTS)]
        self.rider = None
        self.rider_wait = r.uniform(4, 10)
        self.gull = {"x": r.uniform(200, 300), "state": "stand", "t": r.uniform(8, 18), "y": WALL_TOP + 1.0,
                     "flip": r.random() < 0.5}
        self.high = None
        self.high_wait = r.uniform(12, 25)
        self._flap = {}
        self._prepare()                     # at round start, not on the first drawn frame

    # ---- set-up ------------------------------------------------------------
    def _prepare(self):
        """Load the photo layers once and pick window panes in the far houses:
        dark pixels on a facade (not a tree) with lighter wall to either side."""
        bd = self.ctx.image("fons_foto.png")
        water = self.ctx.image("udens.png")
        self.water = pygame.Surface((water.get_width() * 2, water.get_height()))   # two copies side by side
        self.water.blit(water, (0, 0))
        self.water.blit(water, (water.get_width(), 0))
        self.backdrop = bd

        def lum(c):
            return c.r + c.g + c.b

        panes = []
        for y in range(*HOUSES):
            for x in range(1, W - 1):
                c = bd.get_at((x, y))
                if c.a < 255 or (c.g > c.r + 8 and c.g > c.b):
                    continue
                l, r_ = bd.get_at((x - 1, y)), bd.get_at((x + 1, y))
                if l.a == 255 and r_.a == 255 and lum(c) + 60 < min(lum(l), lum(r_)):
                    panes.append((x, y))
        self.rng.shuffle(panes)
        for p in panes[:28]:
            self.windows.append(p)
            self.lit[p] = self.rng.random() < 0.5
        if self.windows:
            self.tv = self.rng.choice(self.windows)

    def _cloud(self, x):
        r = self.rng
        w = r.randint(22, 46)
        s = pygame.Surface((w, 5), pygame.SRCALPHA, 32)
        top, under = _mix(self.pal.daugava, self.pal.plaster, 0.28), _mix(self.pal.daugava, self.pal.brick, 0.35)
        s.fill(top, (3, 1, w - 6, 2))
        for _ in range(3):                        # a few puffs on top
            px = r.randint(2, w - 10)
            s.fill(top, (px, 0, r.randint(5, 9), 1))
        s.fill(under, (5, 3, w - 12, 1))            # the low sun catching its underside
        return {"s": s, "x": x, "y": r.randint(0, 6), "v": r.uniform(1.2, 2.6)}

    def _glint(self, anywhere=False):
        r = self.rng
        y = r.randint(*WATER) if r.random() < 0.7 else r.randint(WATER[0], WATER[0] + 12)
        return {"x": r.uniform(0, W), "y": y, "age": r.uniform(0, 2) if anywhere else 0.0,
                "life": r.uniform(0.8, 2.2), "w": r.choice((1, 2, 2, 3))}

    # ---- time --------------------------------------------------------------
    def tick(self, dt):
        r = self.rng
        self.t += dt
        for c in self.clouds:
            c["x"] += c["v"] * dt
            if c["x"] > W + 4:
                c.update(self._cloud(-50))
        for gl in self.glints:
            gl["age"] += dt
            gl["x"] += 2.5 * dt                   # the canal flows gently to the right
            if gl["age"] > gl["life"]:
                gl.update(self._glint())
        if self.windows:
            self.window_wait -= dt
            if self.window_wait <= 0:
                self.window_wait = r.uniform(0.7, 2.4)
                w = r.choice(self.windows)
                self.lit[w] = not self.lit[w]
        if self.rider is None:
            self.rider_wait -= dt
            if self.rider_wait <= 0:
                d = r.choice((-1, 1))
                self.rider = {"x": -10 if d > 0 else W + 10, "d": d, "v": r.uniform(18, 28),
                              "coat": r.choice((self.pal.carmine, self.pal.tram, self.pal.amber, self.pal.verdigris)),
                              "pedal": 0.0, "walk": r.random() < 0.3}
                if self.rider["walk"]:
                    self.rider["v"] = r.uniform(7, 10)
        else:
            k = self.rider
            k["x"] += k["d"] * k["v"] * dt
            k["pedal"] += dt * (6 if not k["walk"] else 4)
            if k["x"] < -14 or k["x"] > W + 14:
                self.rider = None
                self.rider_wait = r.uniform(12, 26)
        g = self.gull
        g["t"] -= dt
        if g["state"] == "stand" and g["t"] <= 0:
            if r.random() < 0.35:
                g["flip"] = not g["flip"]          # looks the other way
                g["t"] = r.uniform(3, 7)
            else:
                g["state"], g["vx"], g["vy"] = "fly", (1 if g["flip"] else -1) * r.uniform(30, 40), -14.0
        elif g["state"] == "fly":
            g["x"] += g["vx"] * dt
            g["y"] = max(4.0, g["y"] + g["vy"] * dt)
            if g["x"] < -20 or g["x"] > W + 20:
                g["state"], g["t"] = "away", r.uniform(10, 20)
        elif g["state"] == "away" and g["t"] <= 0:
            g["flip"] = r.random() < 0.5            # a gull lands back on the wall
            g.update(state="land", x=r.uniform(40, 290), y=-6.0, t=0.0)
        elif g["state"] == "land":
            g["y"] += 16 * dt
            if g["y"] >= WALL_TOP + 1:
                g.update(state="stand", y=WALL_TOP + 1.0, t=r.uniform(8, 18))
        if self.high is None:
            self.high_wait -= dt
            if self.high_wait <= 0:
                d = r.choice((-1, 1))
                self.high = {"x": -12 if d > 0 else W + 12, "d": d, "y": r.uniform(3, 9), "v": r.uniform(26, 38)}
        else:
            h = self.high
            h["x"] += h["d"] * h["v"] * dt
            h["y"] += math.sin(self.t * 1.5) * 1.5 * dt
            if h["x"] < -16 or h["x"] > W + 16:
                self.high = None
                self.high_wait = r.uniform(14, 30)

    # ---- drawing -------------------------------------------------------------
    def backdrop_layer(self, g):
        """In place of the plain backdrop blit: sky, clouds, the bank, its life."""
        if self.backdrop is None:
            self._prepare()
        lo, pal, t = g.lo, self.pal, self.t
        lo.fill(pal.daugava, (0, 0, W, SKY_H))
        lo.fill(_mix(pal.daugava, pal.brick, 0.18), (0, SKY_H - 4, W, 4))   # dusk low over the roofs
        for c in self.clouds:
            lo.blit(c["s"], (round(c["x"]), c["y"]))
        lo.blit(self.water, (int(t * FLOW) % W - W, WATER_Y))       # the canal, drifting with the flow
        lo.blit(self.backdrop, (0, 0))
        tv_on = int(t * 7) % 5 != 0
        for (x, y), on in self.lit.items():
            if (x, y) == self.tv:
                lo.set_at((x, y), _mix(pal.tram, pal.plaster, 0.45 if tv_on else 0.1))
            elif on:
                lo.set_at((x, y), pal.amber)
        warm, cool = _mix(pal.amber, pal.tram, 0.35), _mix(pal.tram, pal.plaster, 0.55)
        for gl in self.glints:
            f = gl["age"] / gl["life"]
            if 0.15 < f < 0.85:                    # pops in and out, a little lazily
                c = warm if gl["y"] < WATER[0] + 12 else cool
                lo.fill(c, (round(gl["x"]) % W, gl["y"], gl["w"], 1))
        if self.rider:
            self._rider(lo)

    def _rider(self, lo):
        """A cyclist (or a walker) behind the railing, in drawn pixels."""
        pal, k = self.pal, self.rider
        x, base, d = round(k["x"]), WALL_TOP - 1, k["d"]
        ink, skin = pal.balsam, pal.plaster
        if k["walk"]:
            step = int(k["pedal"]) % 2
            lo.fill(k["coat"], (x - 1, base - 7, 3, 5))
            lo.fill(skin, (x - 1, base - 9, 2, 2))
            lo.fill(ink, (x - 1 + step, base - 2, 1, 2))
            lo.fill(ink, (x + 1 - step, base - 2, 1, 2))
        else:
            for wx in (x - 4, x + 4):              # wheels
                pygame.draw.circle(lo, ink, (wx, base - 2), 2, 1)
            pygame.draw.line(lo, ink, (x - 4, base - 2), (x + 1, base - 5))
            pygame.draw.line(lo, ink, (x + 1, base - 5), (x + 4, base - 2))
            lo.fill(k["coat"], (x - 1 - d, base - 10, 3, 4))          # back, leaning forward
            lo.fill(skin, (x + d - (1 if d < 0 else 0), base - 12, 2, 2))
            lo.fill(k["coat"], (x + d * 2 - (1 if d < 0 else 0), base - 9, 1, 2))  # arm to the handlebar
            a = k["pedal"]
            fx, fy = x + round(math.cos(a) * 1.5), base - 3 + round(math.sin(a) * 1.5)
            pygame.draw.line(lo, ink, (x - d, base - 6), (fx, fy))
        # the railing stays in front of whoever passes
        lo.fill(pal.balsam, (x - 7, 20, 15, 1))
        for px in range(((x - 7) // 12) * 12, x + 8, 12):
            if 0 <= px < W:
                lo.fill(pal.balsam, (px, 20, 1, 6))

    def birds(self, g):
        """Gulls, as hd sprites under everything the round draws."""
        try:
            stand = self.ctx.image("kaija.png")
            fly = self.ctx.image("kaija_lido.png")
        except Exception:
            return
        g_ = self.gull
        if g_["state"] == "stand":
            bob = 0.3 if int(self.t * 1.3) % 4 == 0 else 0.0
            g.sprite(stand, g_["x"], g_["y"] + bob, h=9, anchor="midbottom", flip=g_["flip"])
        elif g_["state"] in ("fly", "land"):
            self._glide(g, fly, g_["x"], g_["y"] - 4, 4.5, flap=True)
        if self.high:
            self._glide(g, fly, self.high["x"], self.high["y"], 3.2, flap=int(self.t * 2) % 3 == 0)

    def _glide(self, g, img, x, y, h, flap):
        up = flap and int(self.t * 8) % 2 == 0
        if up:
            key = id(img)
            s = self._flap.get(key)
            if s is None:
                s = pygame.transform.scale(img, (img.get_width(), max(1, img.get_height() // 2)))
                self._flap[key] = s
            g.sprite(s, x, y, h=h / 2)
        else:
            g.sprite(img, x, y, h=h)
