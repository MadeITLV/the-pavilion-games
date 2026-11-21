"""The night street around the chase, alive but out of the way. Everything is
drawn on the lo layer, under the hare, the tram and anything that trips you,
and keeps to the layer it belongs to so the parallax stays honest:

  * stars that twinkle in the far sky (layer 'fons_tali', 0.15 of the scroll)
  * windows going on and off in the blocks, a street lamp that buzzes and
    flickers, both lamps throwing a cone of light (layer 'fons_majas', 0.5)
  * now and then a car with its headlights on the far lane behind the tracks
  * the round's weather: drizzle with rings on the near pavement, or snow

Its own random stream, never ctx.rng, so seeded rounds stay identical.
"""
import math
import random

import pygame

W, H = 320, 180
LAMPS = (98, 238)                 # street lamp posts in fons_majas.png
FAR_K, HOUSE_K = 0.15, 0.5        # how fast each layer scrolls (rules.draw)


def _mix(a, b, f):
    return tuple(round(x + (y - x) * f) for x, y in zip(a, b))


class StreetLife:
    def __init__(self, ctx):
        self.ctx = ctx
        self.pal = pal = ctx.pal
        self.rng = r = random.Random()
        self.t = 0.0
        self.scroll = 0.0
        self.windows = None
        self.flipped = set()
        self.window_wait = 1.0
        self.stars = [((i * 97 + 13) % W, (i * 53 + 7) % 78) for i in range(46)]
        self.dim = {}
        self.buzz = 0.0                     # > 0: the flickering lamp is out
        self.buzz_wait = r.uniform(2, 5)
        self.car = None
        self.car_wait = r.uniform(3, 8)
        self.weather = r.choices(("rain", "snow", "clear"), (55, 30, 15))[0]
        n = {"rain": 70, "snow": 70, "clear": 0}[self.weather]
        self.drops = [self._drop(True) for _ in range(n)]
        self.rings = []
        self.cone = self._cone()
        self.halo = self._halo()
        self.beam = {}
        self.drop_col = _mix(pal.daugava, pal.plaster, 0.38)
        self.flake_col = (pal.plaster, _mix(pal.plaster, pal.concrete, 0.4))
        self.ring_col = _mix(pal.concrete, pal.plaster, 0.3)
        self._find_windows()                # at round start, not on the first drawn frame

    # ---- set-up ----------------------------------------------------------
    def _find_windows(self):
        """The panes in fons_majas.png: each patch of the exact lit or unlit window
        colour (the photographed blocks keep their glass in these two colours) is
        one window, kept as its pixels so it can be switched on or off."""
        img = self.ctx.image("fons_majas.png")
        lit, unlit = self.pal.amber, self.pal.dark(self.pal.daugava, 0.3)
        w, h = img.get_size()
        data = pygame.image.tobytes(img, "RGB")     # one byte string: ten times faster than get_at
        kind = {}
        for y in range(30, min(h, 147)):
            row = data[y * w * 3:(y + 1) * w * 3]
            for pat, is_lit in ((bytes(lit), True), (bytes(unlit), False)):
                i = row.find(pat)
                while i != -1:
                    if i % 3 == 0:                  # on a pixel boundary
                        kind[(i // 3, y)] = is_lit
                        i = row.find(pat, i + 3)
                    else:
                        i = row.find(pat, i + 1)
        out = []
        while kind:
            start, is_lit = kind.popitem()
            px, todo = [start], [start]
            while todo:
                x, y = todo.pop()
                for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if kind.get(q) is is_lit:
                        del kind[q]
                        px.append(q)
                        todo.append(q)
            if len(px) <= 12:                    # a pane, not a run of wall
                out.append((sorted(px), is_lit))
        out.sort()
        self.windows = out

    def _cone(self):
        h = 48
        s = pygame.Surface((41, h), pygame.SRCALPHA, 32)
        warm = _mix(self.pal.amber, self.pal.plaster, 0.15)
        for y in range(h):
            half = 2 + y * 18 // h
            a = int(78 - 46 * y / h)
            s.fill((*warm, a // 2), (20 - half, y, half * 2 + 1, 1))
            s.fill((*warm, a), (20 - half // 2, y, half + 1, 1))
        return s

    def _halo(self):
        s = pygame.Surface((15, 9), pygame.SRCALPHA, 32)
        warm = self.pal.amber
        pygame.draw.ellipse(s, (*warm, 40), (0, 0, 15, 9))
        pygame.draw.ellipse(s, (*warm, 70), (4, 2, 7, 5))
        return s

    def _drop(self, anywhere=False):
        r = self.rng
        land = r.uniform(158, 178) if r.random() < 0.35 else H + 4      # some hit the near pavement
        return [r.uniform(0, W + 40), r.uniform(-10, H) if anywhere else r.uniform(-20, -2),
                r.uniform(0.8, 1.2), r.uniform(0, math.tau), land]

    # ---- time --------------------------------------------------------------
    def tick(self, dt, scroll):
        r = self.rng
        moved = scroll - self.scroll
        self.scroll = scroll
        self.t += dt
        if self.windows:
            self.window_wait -= dt
            if self.window_wait <= 0:
                self.window_wait = r.uniform(0.6, 2.0)
                i = r.randrange(len(self.windows))
                self.flipped ^= {i}
                if len(self.flipped) > 14:           # a few at a time, the rest go back
                    self.flipped.discard(min(self.flipped - {i}))
        for k in list(self.dim):
            self.dim[k] -= dt
            if self.dim[k] <= 0:
                del self.dim[k]
        if r.random() < dt * 3:
            self.dim[r.randrange(len(self.stars))] = r.uniform(0.15, 0.6)
        # the buzzing lamp: long spells lit, then a stutter of short outages
        if self.buzz > 0:
            self.buzz -= dt
        else:
            self.buzz_wait -= dt
            if self.buzz_wait <= 0:
                self.buzz = r.uniform(0.04, 0.16)
                self.buzz_wait = r.uniform(0.05, 0.3) if r.random() < 0.6 else r.uniform(3, 8)
        if self.car is None:
            self.car_wait -= dt
            if self.car_wait <= 0:
                toward = r.random() < 0.7         # most come toward you, the odd one goes your way
                self.car = {"x": W + 40 if toward else -40, "d": -1 if toward else 1,
                            "v": r.uniform(90, 130) if toward else r.uniform(16, 30),
                            "body": r.choice((self.pal.carmine, self.pal.tram, self.pal.concrete,
                                              self.pal.verdigris, self.pal.plaster))}
        else:
            c = self.car
            if c["d"] < 0:                       # oncoming: its own speed plus the street's
                c["x"] -= c["v"] * dt + moved * HOUSE_K
            else:                                # your way: it slowly pulls ahead of you
                c["x"] += c["v"] * dt
            if c["x"] < -70 or c["x"] > W + 70:
                self.car = None
                self.car_wait = r.uniform(5, 12)
        if self.weather == "rain":
            for d in self.drops:
                d[1] += 230 * d[2] * dt
                d[0] -= (40 + moved / max(dt, 1e-6) * 0.3) * dt
                if d[1] > d[4] or d[0] < -10:
                    if d[4] < H:
                        self.rings.append([d[0], d[4], 0.0])
                    d[:] = self._drop()
        elif self.weather == "snow":
            for d in self.drops:
                d[1] += 22 * d[2] * dt
                d[0] -= (6 + moved / max(dt, 1e-6) * 0.25) * dt
                if d[1] > H or d[0] < -10:
                    d[:] = self._drop()
        for ring in self.rings:
            ring[0] -= moved                        # rings sit on the pavement and roll with it
            ring[2] += dt
        self.rings = [g for g in self.rings if g[2] < 0.45][-24:]

    # ---- drawing -------------------------------------------------------------
    def _xs(self, x, k):
        """Screen x of a point at x in a tiling 320-wide layer scrolled at k."""
        x0 = -int(self.scroll * k) % W
        return (x + x0 - W, x + x0)

    def after_far(self, g):
        lo = g.lo
        bg = self.pal.balsam
        for i in self.dim:
            sx, sy = self.stars[i]
            for x in self._xs(sx, FAR_K):
                if 0 <= x < W:
                    lo.set_at((x, sy), bg)

    def after_houses(self, g):
        lo, pal = g.lo, self.pal
        if self.windows is None:
            self._find_windows()
        if self.flipped:
            unlit = pal.dark(pal.daugava, 0.3)
            for i in self.flipped:
                px, lit = self.windows[i]
                c = unlit if lit else pal.amber
                for dx in self._xs(0, HOUSE_K):
                    if -W < dx + px[0][0] < W:
                        for x, y in px:
                            if 0 <= x + dx < W:
                                lo.fill(c, (x + dx, y, 1, 1))
        for n, lx in enumerate(LAMPS):
            if n == 1 and self.buzz > 0:
                for x in self._xs(lx, HOUSE_K):        # the dead lamp head
                    if -8 < x < W + 8:
                        lo.fill(pal.dark(pal.amber, 0.5), (x - 6, 97, 4, 2))
                continue
            for x in self._xs(lx, HOUSE_K):
                if -30 < x < W + 30:
                    lo.blit(self.cone, (x - 5 - 20, 99))
                    lo.blit(self.halo, (x - 5 - 7, 94))
        if self.car:
            self._car(lo)

    def _car(self, lo):
        """A boxy 90s saloon, dark against the night, lights on."""
        c, pal = self.car, self.pal
        x, base, d = round(c["x"]), 141, c["d"]
        body = pal.dark(c["body"], 0.55)
        lo.fill(body, (x - 11, base - 6, 22, 4))                 # body
        lo.fill(body, (x - 6 + d, base - 9, 11, 3))              # cabin
        lo.fill(_mix(pal.daugava, pal.amber, 0.25), (x - 5 + d, base - 8, 4, 2))  # a lit dashboard behind glass
        lo.fill(_mix(pal.daugava, pal.amber, 0.25), (x + d, base - 8, 4, 2))
        for wx in (x - 7, x + 6):
            lo.fill(pal.balsam, (wx - 1, base - 2, 3, 2))
        front = x + 10 * d if d > 0 else x - 11
        back = x - 11 if d > 0 else x + 10
        lo.fill(pal.white, (front, base - 5, 1, 1))
        lo.fill(pal.carmine, (back, base - 5, 1, 1))
        beam = self.beam.get(d)
        if beam is None:
            beam = pygame.Surface((44, 7), pygame.SRCALPHA, 32)
            warm = _mix(pal.plaster, pal.amber, 0.25)
            for i in range(44):
                a = int(110 * (1 - i / 44))
                half = 1 + i * 3 // 44
                beam.fill((*warm, a), (i if d > 0 else 43 - i, 3 - half, 1, half * 2 + 1))
            self.beam[d] = beam
        lo.blit(beam, (front + 1 if d > 0 else front - 44, base - 8))

    def after_street(self, g):
        lo = g.lo
        if self.weather == "rain":
            col = self.drop_col
            for x, y, sp, _, _ in self.drops:
                xi, yi = round(x), round(y)
                pygame.draw.line(lo, col, (xi, yi), (xi - 1, yi + 3))
            for x, y, age in self.rings:
                w = 2 + round(age * 14)
                if 0 < x < W:
                    pygame.draw.ellipse(lo, self.ring_col, (round(x) - w // 2, round(y) - 1, w, 3), 1)
        elif self.weather == "snow":
            t = self.t
            for x, y, sp, ph, _ in self.drops:
                if 0 <= y < H:
                    fx = round(x + math.sin(t * 1.4 + ph) * 3) % W
                    if sp > 1.1:                  # the near flakes are bigger, the far ones dimmer
                        lo.fill(self.flake_col[0], (fx, round(y), 2, 2))
                    else:
                        lo.set_at((fx, round(y)), self.flake_col[1])
