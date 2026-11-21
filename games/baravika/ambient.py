"""The forest breathing behind the play: things that move but never ask to be
looked at. Drawn on the lo layer under every mushroom, except the squirrel,
which is a small hd sprite drawn before them.

  * a far wall of real pines (a digitized photo, tools/digitize_scenery.py)
  * a ragged canopy fringe whose boughs sway a pixel or two
  * slanted light shafts that slowly breathe, with dust motes in them
  * pine needles and the odd birch leaf tumbling down
  * a red squirrel bounding along the far forest floor every half minute

Everything here draws from its own random stream, never ctx.rng, so a seeded
round plays the same with or without it.
"""
import math
import random

import pygame

from .core import P, W, HOR, FOOT

NEEDLES = 22
MOTES = 12


def _dark(c, f):
    return tuple(round(a + (b - a) * f) for a, b in zip(c, (20, 14, 22)))


def _lite(c, f):
    return tuple(round(a + (b - a) * f) for a, b in zip(c, (255, 250, 235)))


class ForestLife:
    def __init__(self, image):
        self.rng = random.Random()
        self.image = image
        self.t = 0.0
        r = self.rng
        self.far = None
        try:
            self.far = image("meza_tals.png")
        except Exception:          # the photo layer is optional; the drawn wall stays
            self.far = None
        self.boughs = [self._bough(x) for x in range(-14, W + 10, 30)]
        self.shafts = [self._shaft(r.randint(36, 60)) for _ in range(3)]
        self.shaft_x = [r.uniform(20, 90), r.uniform(130, 190), r.uniform(230, 290)]
        self.shaft_ph = [r.uniform(0, math.tau) for _ in range(3)]
        self.needles = [self._needle(True) for _ in range(NEEDLES)]
        self.motes = [[0, 0, 9.0, 1.0] for _ in range(MOTES)]       # x, y, age, life
        self.squirrel = None
        self.squirrel_wait = r.uniform(6, 14)

    # ---- one-off pictures -------------------------------------------------
    def _bough(self, x0):
        """A clump of pine boughs hanging from the top edge, 40 x 22 lo pixels."""
        r = self.rng
        s = pygame.Surface((40, 22), pygame.SRCALPHA, 32)
        deep, mid, tip = _dark(P["mossdark"], 0.5), _dark(P["mossdark"], 0.2), P["moss"]
        s.fill(deep, (0, 0, 40, 3))
        for _ in range(4):
            cx, cy = r.randint(5, 35), r.randint(1, 5)
            ln = r.randint(9, 17)
            dx = r.choice((-1, 1))
            pygame.draw.polygon(s, deep, [(cx - 7, 0), (cx + 7, 0), (cx + dx * 4, cy + ln)])
            for k in range(0, ln, 2):                 # needles fanning off the drooping twig
                y = cy + k
                x = cx + dx * k // 4
                spread = 4 - k * 3 // (ln + 1)
                pygame.draw.line(s, mid, (x, y), (x - spread, y + 2))
                pygame.draw.line(s, mid, (x, y), (x + spread, y + 2))
            s.set_at((max(0, min(39, cx + dx * 4)), min(21, cy + ln)), tip)
            s.set_at((max(0, min(39, cx + dx * 3 - 2)), min(21, cy + ln - 3)), tip)
        return [s, x0, r.uniform(0, math.tau), r.uniform(0.5, 0.9)]

    def _shaft(self, w):
        """A slanted shaft of light, strongest under the canopy, gone by the path."""
        h = FOOT - 14
        lean = 46
        s = pygame.Surface((w + lean, h), pygame.SRCALPHA, 32)
        warm = _lite(P["amber"], 0.55)
        for y in range(h):
            a = int(80 * (1 - y / h) ** 1.15)
            if a <= 0:
                continue
            x = lean * y / h
            # soft edges: a brighter core and a faint rim, in whole lo pixels
            s.fill((*warm, a // 2), (round(x), y, w, 1))
            s.fill((*warm, a), (round(x + w * 0.25), y, round(w * 0.5), 1))
        return s

    def _needle(self, anywhere=False):
        r = self.rng
        leaf = r.random() < 0.12
        col = r.choice((P["amber"], _dark(P["brick"], 0.2), _dark(P["amber"], 0.35))) if not leaf \
            else r.choice((P["amber"], _lite(P["amber"], 0.3)))
        return {"x": r.uniform(0, W), "y": r.uniform(14, FOOT) if anywhere else r.uniform(4, 14),
                "vy": r.uniform(9, 16) if not leaf else r.uniform(6, 10),
                "ph": r.uniform(0, math.tau), "sw": r.uniform(4, 9) if leaf else r.uniform(1, 3),
                "spin": r.uniform(2, 5), "leaf": leaf, "c": col}

    # ---- time -----------------------------------------------------------
    def tick(self, dt):
        r = self.rng
        self.t += dt
        for n in self.needles:
            n["y"] += n["vy"] * dt
            if n["y"] > FOOT + 6:
                n.update(self._needle())
        for m in self.motes:
            m[2] += dt
            if m[2] > m[3]:
                i = r.randrange(3)
                yy = r.uniform(20, 110)
                m[:] = [self.shaft_x[i] + 46 * yy / (FOOT - 14) + r.uniform(4, 30), yy, 0.0, r.uniform(1.2, 2.6)]
        if self.squirrel is None:
            self.squirrel_wait -= dt
            if self.squirrel_wait <= 0:
                d = r.choice((-1, 1))
                self.squirrel = {"x": -12 if d > 0 else W + 12, "d": d, "v": r.uniform(48, 64),
                                 "stop": r.uniform(80, 240), "rest": r.uniform(0.6, 1.4), "hop": 0.0}
        else:
            s = self.squirrel
            stopped = abs(s["x"] - s["stop"]) < 3 and s["rest"] > 0
            if stopped:                      # it stops, sits up, looks at you, runs on
                s["rest"] -= dt
            else:
                s["x"] += s["d"] * s["v"] * dt
                s["hop"] += dt
            if s["x"] < -20 or s["x"] > W + 20:
                self.squirrel = None
                self.squirrel_wait = r.uniform(22, 40)

    # ---- drawing ------------------------------------------------------------
    def far_wall(self, g):
        """Right after the sky: the photographed pines, under the drawn far trunks."""
        if self.far is not None:
            g.lo.blit(self.far, (0, 0))

    def canopy_and_light(self, g):
        """After the forest floor and near trunks, before anything on the path."""
        lo, t = g.lo, self.t
        for i, s in enumerate(self.shafts):
            breathe = 0.55 + 0.45 * math.sin(t * 0.35 + self.shaft_ph[i])
            s.set_alpha(int(255 * breathe))
            lo.blit(s, (round(self.shaft_x[i] + math.sin(t * 0.07 + i) * 6), 13))
        mote = _lite(P["amber"], 0.7)
        for x, y, age, life in self.motes:
            if age < life and int(age * 5) % 3 != 2:
                lo.set_at((round(x + math.sin(age * 2 + y) * 2) % W, round(y - age * 2)), mote)
        for n in self.needles:
            x = n["x"] + math.sin(t * 1.3 + n["ph"]) * n["sw"]
            y = n["y"]
            if n["leaf"]:
                w = 2 if math.sin(t * n["spin"] + n["ph"]) > 0 else 1
                lo.fill(n["c"], (round(x), round(y), w, 1))
            else:
                a = t * n["spin"] + n["ph"]
                dx, dy = round(math.cos(a) * 1.4), round(math.sin(a) * 1.4)
                pygame.draw.line(lo, n["c"], (round(x), round(y)), (round(x) + dx, round(y) + dy))
        for s, x0, ph, sp in self.boughs:
            sway = math.sin(t * sp + ph) * 1.3 + math.sin(t * 0.21) * 0.8
            lo.blit(s, (round(x0 + sway), 13))

    def squirrel_sprite(self, g):
        s = self.squirrel
        if s is None:
            return
        try:
            img = self.image("vavere.png")
        except Exception:
            return
        stopped = abs(s["x"] - s["stop"]) < 3 and s["rest"] > 0
        hop = 0.0 if stopped else abs(math.sin(s["hop"] * 11)) * 2.5
        g.sprite(img, s["x"], HOR + 6 - hop, h=8 if not stopped else 8.6, anchor="midbottom",
                 flip=s["d"] > 0)                    # the photo faces left


class ForestPhotos:
    """The forest itself from photographs (tools/digitize_forest.py): bark on
    the far and near trunks, a moss and needle floor laid in perspective that
    moves with the walk, and ferns and stumps along the path. Positions follow
    the drawn forest core.Rules.draw() lists (same formulas, read-only), so
    the walk, the parallax and the fly-agaric sway stay as they were. Every
    picture is built once and cached; a frame is only blits."""

    BARKS = ("priede1", "berzs1", "priede2", "berzs2")
    TRUNK_H = 192                  # tallest near trunk, lo pixels
    MIPS = (1.25, 0.9, 0.65, 0.48, 0.35, 0.26, 0.19, 0.14, 0.1)
    VSCALE = 250.0                 # floor texture rows per z unit at scale 1

    def __init__(self, image):
        self.ok = False
        try:
            self.bark = [image(f"stumbrs_{n}.png") for n in self.BARKS]
            self.floor = image("meza_zeme.png")
            self.fern = image("paparde.png")
            self.stump = image("celms.png")
        except Exception:          # the drawn forest stays if the photos are missing
            return
        self.ok = True
        self.trunks = {}
        self._far = None
        self._mips = None
        self._haze = None

    # ---- pictures, built once ----------------------------------------------
    def trunk(self, v, w, h=None, dim=0.0):
        """Bark strip v at w lo pixels wide, the grain kept in proportion, h tall."""
        h = h or self.TRUNK_H
        key = (v, w, h, dim)
        s = self.trunks.get(key)
        if s is None:
            src = self.bark[v]
            th = max(2, round(src.get_height() * w / src.get_width()))
            tile = pygame.transform.smoothscale(src, (w, th)) if w >= 6 else pygame.transform.scale(src, (w, th))
            s = pygame.Surface((w, h))
            y = h
            while y > 0:                 # the grain starts at the root
                y -= th
                s.blit(tile, (0, y))
            if dim:
                veil = pygame.Surface((w, h))
                veil.fill(P["night"])
                veil.set_alpha(round(255 * dim))
                s.blit(veil, (0, 0))
            self.trunks[key] = s
        return s

    def mips(self):
        """The floor texture at a few scales, each tiled to the screen's width
        about its centre line, so a row can be lifted out at any depth."""
        if self._mips is None:
            self._mips = []
            tw, th = self.floor.get_size()
            for f in self.MIPS:
                w, h = max(4, round(tw * f)), max(2, round(th * f))
                tile = pygame.transform.smoothscale(self.floor, (w, h)) if f < 1 else \
                    pygame.transform.scale(self.floor, (w, h))
                strip = pygame.Surface((W, h))
                x0 = (W // 2) % w - w
                for x in range(x0, W, w):
                    strip.blit(tile, (x, 0))
                self._mips.append((f, h, strip))
            # the floor darkens into the dusk toward the far forest
            rows = FOOT - HOR - 4
            self._haze = pygame.Surface((W, rows), pygame.SRCALPHA, 32)
            for y in range(rows):
                a = int(215 * max(0.0, 1 - y / rows) ** 2.2)
                self._haze.fill((*_dark(P["mossdark"], 0.55), a), (0, y, W, 1))
        return self._mips

    # ---- drawing ------------------------------------------------------------
    def far_trunks(self, g, sway):
        """The thin trunks in front of the photographed pine wall."""
        for n in range(14):
            x = (n * 26 + 7) % W
            lean = sway * (1 if n % 2 else -1)
            g.lo.blit(self.trunk((n * 3) % 4, 5 + n % 3, HOR + 4, dim=0.45), (round(x + lean), 0))

    def ground(self, g, scroll):
        lo = g.lo
        mips = self.mips()
        top = HOR + 4
        for y in range(top, g.lo.get_height()):
            s = (y + 0.5 - HOR) / (FOOT - HOR)
            z = (1 / s - 1) / 2.5
            d = (z + scroll) * self.VSCALE
            f, h, strip = mips[-1]
            for m in mips:               # the nearest scale at or under this depth's
                if m[0] <= s * 1.1:
                    f, h, strip = m
                    break
            lo.blit(strip, (0, y), (0, int(d * f) % h, W, 1))
        lo.blit(self._haze, (0, top))
        lo.fill(P["mossdark"], (0, top, W, 1))

    def near(self, g, scroll, sway, project):
        """Trunks either side of the path and the ferns and stumps by it, far to near."""
        things = []
        for k in range(6):
            u = k / 6.0 - scroll / 1.8
            z = (u % 1.0) * 1.8 - 0.1
            lap = math.floor(u)          # a new tree each time the slot comes round
            for side in (-1, 1):
                lane = side * (2.25 + 0.5 * ((k * 7 + (side > 0)) % 3))
                v = (k * 3 + (side > 0) * 5 - lap * 7) % len(self.bark)
                things.append((z, "trunk", lane, side, v))
        for k in range(5):
            u = k / 5.0 + 0.07 - scroll / 1.8
            z = (u % 1.0) * 1.8 - 0.1
            lap = math.floor(u)
            side = 1 if (k + lap) % 2 else -1
            stump = (k * 5 + lap * 3) % 4 == 0
            lane = side * (1.78 + 0.12 * ((k * 3 - lap) % 3))
            things.append((z, "stump" if stump else "fern", lane, side, (k + lap) % 2))
        things.sort(key=lambda t: -t[0])
        lo = g.lo
        for z, kind, lane, side, v in things:
            x, y, s = project(lane, z)
            if kind == "trunk":
                w = max(2, int(16 * s))
                lean = sway * s * side
                tx = round(x - w / 2 + lean)
                lo.blit(self.trunk(v, w), (tx, round(y) - self.TRUNK_H))
                root = max(2, round(w + 6 * s))
                pygame.draw.ellipse(lo, _dark(P["mossdark"], 0.35),
                                    (round(x + lean - root / 2), round(y - 2 * s), root, max(2, round(4 * s))))
            elif s > 0.22:
                h = (30 if kind == "stump" else 42) * s
                img = self.stump if kind == "stump" else self.fern
                g.sprite(img, x + sway * s * side * 0.5, y + 2 * s, h=round(h * 2) / 2, anchor="midbottom",
                         flip=(side < 0) != bool(v))
