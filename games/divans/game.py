"""Dīvāns as an engine plug-in. rules.py holds the game; this file reads where the
players' hands are, hangs the sofa between them and draws the stairwell.

The figures on the screen are the engine's mirror of the players (inp.stage,
inp.mirror, g.figure), so the sofa sits in the hands that carry it."""
import math

import pygame
from rbg import Game, Result

from . import rules
from .rules import Round

W, H = rules.W, rules.H
CEIL, FLOOR = rules.CEIL, rules.FLOOR
HEIGHT = 96                         # screen units a standing player is tall
STAND = {1: (160,), 2: (rules.SPAN[2][0], rules.SPAN[2][1])}
PAINT = (104, 150, 132)             # the lower half of every stairwell wall
DENSITY = 4                         # photo sprite pixels per lo unit
BAR = 80                            # the HUD bar of how far up the house we are, lo units wide


class Divans(Game):
    def start(self, ctx):
        self.ctx = ctx
        self.n = len(ctx.players)                      # 1 holds both ends, 2 hold an end each
        self.round = Round(rng=ctx.rng, flow=getattr(ctx, "flow", None), players=self.n)
        self.fx = ctx.fx
        self.inps = []
        self.clock = 0.0
        self.scroll = 0.0                              # how far the stairwell has gone by
        self.watchers = 0
        self.note = ("", 0.0, ctx.pal.plaster)
        self.loose = []                                # [x, y, vx, vy, spin]: cushions knocked off
        self.stray = None                              # [x, dir]: the cat on the floor after it slid off
        self.fitted = {}                               # photo sprites stretched to a thing's box, by size
        self.later = []                                # [seconds, what, n]: the home tally, played out in beats
        self.hop = 0.0                                 # seconds of the cat's jump for joy
        self.fled = False                              # the cat jumped off a wedged sofa

    def format_score(self, n):
        return str(n)

    # ------------------------------------------------------------ update
    def _ends(self):
        """The y of the left and right carrying point, from the hands in the picture."""
        got = []
        for p in self.inps:
            m = p.mirror()
            got.append([m[k] for k in ("l_wrist", "r_wrist") if k in m])
        if self.n == 2:
            return [sum(y for _, y in h) / len(h) if h else None for h in (got + [[], []])[:2]]
        hands = sorted(got[0]) if got else []          # one player: the hand on the left holds the left end
        if len(hands) < 2:
            return [None, None]
        return [hands[0][1], hands[1][1]]

    def update(self, dt, inp):
        r, t, pal, fx = self.round, self.ctx.t, self.ctx.pal, self.fx
        self.clock += dt
        self.inps = list(inp.players[:self.n])
        for i, p in enumerate(self.inps):
            p.stage(cx=STAND[self.n][i], floor_y=FLOOR, height=HEIGHT)
        crowd = getattr(inp, "crowd", None)
        self.watchers = crowd.count if crowd else 0
        if crowd and (crowd.cheered or crowd.jumps):
            r.cheer()
        if r.phase == "PLAY":
            self.scroll += r.speed() * dt
        r.update(dt, self._ends())

        for kind, x, y, info in r.events:
            if kind == "clear":
                if info["near"]:
                    fx.good(x, y - 14, t("say.near", n=info["points"]), pal.amber)
                else:
                    fx.pop(f"+{info['points']}", x, y - 14, pal.plaster, 1.0, rise=14)
                self.ctx.combo_sound(info["streak"], 0.6)
                if info["streak"] % rules.STREAK_N == 0 and info["mult"] > 1:
                    fx.pop(f"X{info['mult']}", x, y - 28, pal.amber, 1.6)
                    self.ctx.sound("coin", 0.7)
            elif kind == "bump":
                fx.bad(x, y, t("say.free" if info["free"] else "say.bump"))
                self.ctx.sound("thud", 1.0)
                fx.dust(x, y + rules.THICK, n=6, color=pal.plaster, width=12)    # plaster off the wall
                if not info["free"]:
                    fx.hitstop(0.05)                                             # the knock lands
                    self.loose.append([x, y - 8, -60.0, -140.0, 0.0])
                    self.ctx.sound("hurt", 0.6)
                    line = t("neighbour.n%d" % (r.bumps % 5))      # a neighbour has something to say
                    fx.pop(line, min(W - 70, max(70, x + 40)), 150, pal.plaster, 1.0, life=1.8, rise=6)
                    if info["cushions"] == 0:                      # the next knock wedges it: say so, once
                        fx.banner(t("say.last"), pal.carmine, 2.0, 1.6, y=44)
                        self.ctx.sound("count", 0.6, pitch=-5)
            elif kind == "stuck":
                fx.bad(x, y, t("say.bump"))
                fx.shake(0.4)
                fx.hitstop(0.12)
                fx.shards(x, y, pal.brick, 8, 80)                  # a splinter of the frame, a tuft of the sofa
                fx.dust(x, y + rules.THICK, n=14, color=pal.plaster, width=30)
                self.ctx.sound("thud", 1.0)
                self.ctx.sound("crunch", 0.7)
                if r.cat_on:                                       # the cat has had enough of moving day
                    cx, cy = r.cat_xy()
                    fx.pop(t("say.cat_off"), cx, cy - 12, pal.plaster, 1.4)
                    self.ctx.sound("meow", 0.8)
                    self.fled = True
                    self.stray = [cx, -1]
            elif kind == "cat_off":
                fx.pop(t("say.cat_off"), x, y - 10, pal.plaster, 1.4)
                fx.burst(x, y, pal.balsam, n=6, speed=40, life=0.4, size=1)      # fur
                self.ctx.sound("boing", 0.7)
                self.ctx.sound("meow", 0.7)
                self.stray = [x, info["side"]]
            elif kind == "cat_back":
                self.stray = None
                fx.ring(x, y - 6, 2, 14, pal.amber, 0.35)
                self.ctx.sound("blip", 0.6)
        for key, f in r.messages:
            if key == "go":
                self.note = (t("say.go"), 1.2, pal.amber)
                self.ctx.sound("go", 0.6)
            elif key == "floor":
                self.note = (t("say.floor", n=f["n"], points=f["points"]), 2.2, pal.amber)
                self.ctx.sound("chime", 0.8)
                fx.bump("floor")
                fx.bump("score")
                fx.ring(W / 2 - BAR / 2 + BAR * (f["n"] - 1) / rules.FLOORS, 15, 2, 12, pal.amber, 0.4)
                if f["cat"]:
                    fx.pop(t("say.cat"), W / 2, 152, pal.plaster, 1.0, life=1.8, rise=4)
            elif key == "home":
                self._home(f)
            elif key == "stuck":
                self.note = (t("say.stuck", n=f["floor"]), 9.0, pal.lite(pal.carmine, 0.3))
                self.ctx.sound("lose")
            elif key == "cheer":
                fx.banner(t("say.cheer"), pal.amber, 1.0, 1.4, y=112)
                self.ctx.sound("cheer", 0.6)
        self.note = (self.note[0], self.note[1] - dt, self.note[2])
        self.hop = max(0.0, self.hop - dt)
        for item in self.later:                                            # the home tally, a beat at a time
            item[0] -= dt
        due = [item for item in self.later if item[0] <= 0]
        self.later = [item for item in self.later if item[0] > 0]
        for _, what, n in due:
            if what == "cushion":                                          # every cushion still on pays, one by one
                x, y = self._cushion_xy(n)
                fx.pop(f"+{rules.CUSHION_POINTS}", x, y - 10, pal.amber, 1.2, life=1.1, rise=18)
                fx.burst(x, y, pal.amber, n=8, speed=50, life=0.4, size=1)
                self.ctx.sound("coin", 0.6, pitch=3 * n)
            elif what == "next":                                           # and the next house is already waiting
                fx.banner(t("say.next", n=n), pal.amber, 2.0, 1.8, y=52)
                self.ctx.sound("go", 0.5)

        for c in self.loose:
            c[3] += 420 * dt
            c[0] += c[2] * dt
            c[1] += c[3] * dt
            c[4] += 400 * dt
        self.loose = [c for c in self.loose if c[1] < H + 10]
        if self.stray:
            self.stray[0] += self.stray[1] * 30 * dt
            if not 8 < self.stray[0] < W - 8:
                self.stray[1] = -self.stray[1]

        if r.done:
            return self._result()
        return None

    def _home(self, f):
        """The sofa is in: a moment for it before the next house starts."""
        t, pal, fx = self.ctx.t, self.ctx.pal, self.fx
        fx.banner(t("say.home"), pal.amber, 3.0, 1.8, y=50)
        fx.pop(f"+{f['points']}", 40, 24, pal.amber, 1.6, life=1.6, rise=8)        # under the score it joins
        fx.confetti(n=70)
        fx.flash(pal.amber, 0.25, 80)
        fx.ring(W / 2, 64, 6, 90, pal.amber, 0.6, 2)
        fx.shake(0.2)
        fx.bump("score")
        self.ctx.sound("fanfare")
        self.note = ("", 0.0, pal.amber)
        self.hop = 0.5                                                     # the cat jumps for joy
        self.later = [[0.6 + 0.25 * i, "cushion", i] for i in range(f["cushions"])]
        self.later.append([2.0, "next", f["houses"] + 1])

    def _cushion_xy(self, i):
        """The middle of the ith cushion on the sofa, as _sofa draws it."""
        r = self.round
        lx, rx = r.lx - 9, r.rx + 9
        x = lx + 11 + (i + 0.5) * (rx - lx - 22) / rules.CUSHIONS
        return x, r.y_at(x) - rules.THICK - 1

    def _result(self, **more):
        res = self.round.result()
        return Result(res["score"], detail=dict(res["details"], **more),
                      title=self.ctx.t("rank." + res["rank"]),
                      scores=res["by"] if self.n == 2 else None)

    def abort(self):
        return self._result(left_early=True)

    # ------------------------------------------------------------ drawing
    def draw(self, g):
        self._stairwell(g)
        for p in self.inps:
            g.figure(p, style="dressed")
        self._sofa(g)
        self._things(g)
        self._hud(g)

    def _colours(self, pal):
        """The stairwell's mixed colours, worked out once instead of every frame."""
        c = self.__dict__.get("_c")
        if c is None:
            c = self._c = {
                "wall": pal.dark(pal.verdigris, 0.2), "frame": pal.dark(pal.brick, 0.6),
                "scuff": pal.dark(PAINT, 0.15), "tile": pal.dark(pal.concrete, 0.15),
                "rail": pal.dark(pal.brick, 0.3), "shine": pal.lite(pal.brick, 0.15),
                "glow": {lamp: (pal.lite(pal.plaster, 0.25 * lamp), pal.lite(pal.amber, 0.5 * lamp))
                         for lamp in (0.85, 1.0)},
            }
        return c

    def _backdrop(self, lo, pal):
        """The walls, slab and floor that never move: drawn once, blitted every frame."""
        base = self.__dict__.get("_base")
        if base is None:
            base = self._base = pygame.Surface(lo.get_size(), 0, lo)
            base.fill(pal.plaster)
            pygame.draw.rect(base, pal.dark(pal.concrete, 0.35), (0, 0, W, CEIL))                  # the ceiling slab
            pygame.draw.rect(base, pal.dark(pal.concrete, 0.55), (0, CEIL - 2, W, 2))
            pygame.draw.rect(base, PAINT, (0, 104, W, FLOOR - 104))                                # oil paint, shoulder high
            pygame.draw.rect(base, pal.dark(PAINT, 0.3), (0, 102, W, 2))
            pygame.draw.rect(base, pal.concrete, (0, FLOOR, W, H - FLOOR))
            pygame.draw.rect(base, pal.dark(pal.concrete, 0.3), (0, FLOOR, W, 2))
        lo.blit(base, (0, 0))

    def _stairwell(self, g):
        lo, pal, r = g.lo, g.pal, self.round
        c = self._colours(pal)
        self._backdrop(lo, pal)
        off = self.scroll
        window, door = self.ctx.image("logs.png"), self.ctx.image("durvis.png")
        for i in range(-1, 4):                                                               # landing windows between the doors
            n = int(off // 140) + i
            x = n * 140 - off + 130
            if -40 < x < W + 10 and n >= 0:
                lo.blit(window, (round(x) - 2, 52))                                         # a photographed landing window
                pygame.draw.rect(lo, pal.plaster, (x - 4, 92, 38, 3))                       # the sill
                if n % 3 == 1:                                                              # someone's geranium
                    pygame.draw.rect(lo, pal.brick, (x + 4, 85, 7, 7))
                    for dx, dy in ((5, 81), (8, 79), (10, 82), (6, 78)):
                        lo.fill(c["wall"], (x + dx, dy + 2, 2, 3))
                        lo.fill(pal.carmine, (x + dx, dy, 2, 2))
        for i in range(-1, 4):                                                               # doors going by
            n = int(off // 140) + i
            x = n * 140 - off + 60
            if -40 < x < W + 10 and n >= 0:
                pygame.draw.rect(lo, c["frame"], (x - 1, 90, 32, FLOOR - 90))                # the frame
                lo.blit(door, (round(x), 91))                                               # a photographed flat door
                lo.fill(pal.balsam, (x + 14, 102, 2, 2))                                     # the peephole
                pygame.draw.rect(lo, pal.amber, (x + 3, 131, 3, 3))                         # the handle
                pygame.draw.rect(lo, c["frame"], (x - 2, FLOOR - 1, 34, 2))                  # a doormat
                g.text(str(1 + n % 20 + 3 * (n // 3)), x + 15, 92, pal.plaster, align="center")
                pygame.draw.rect(lo, c["scuff"], (x + 34, 118 + n % 4 * 5, 6, 3))            # scuffs in the paint
        lamp = 1.0 if math.sin(self.clock * 31) > 0.97 else 0.85                             # the bulb buzzes now and then
        glow, bulb = c["glow"][lamp]
        for i in range(-1, 4):                                                               # bare bulbs under the slab
            n = int(off // 140) + i
            x = n * 140 - off + 95
            if -30 < x < W + 30:
                pygame.draw.circle(lo, glow, (round(x), CEIL + 12), 16)
                pygame.draw.line(lo, pal.balsam, (round(x), CEIL), (round(x), CEIL + 8), 1)
                pygame.draw.circle(lo, bulb, (round(x), CEIL + 11), 3)
        for i in range(-1, 12):                                                              # floor tiles
            x = (i * 32) - off % 32
            lo.fill(c["tile"], (x, FLOOR + 2, 1, H - FLOOR))
        for i in range(-1, 8):                                                               # the railing in front
            x = (i * 48) - (off * 1.25) % 48
            lo.fill(pal.balsam, (x, H - 12, 2, 12))
            lo.fill(pal.balsam, (x + 24, H - 12, 1, 12))
        lo.fill(c["rail"], (0, H - 13, W, 3))
        lo.fill(c["shine"], (0, H - 13, W, 1))                                               # worn shiny by hands

    @staticmethod
    def _shear(g, img, lx, rx, yl, yr, top):
        """Blit img (an hd sprite spanning lo x lx..rx) sheared, not rotated, along the
        line from (lx, yl) to (rx, yr): one lo column at a time, each dropped to the
        line, so the shape keeps the rules' upright thickness at any tilt.
        top: where the sprite's top edge sits, in lo units from the line."""
        k, hd = g.scale, g.hd
        w, h = img.get_size()
        x0 = round(lx * k)
        slope = (yr - yl) / (rx - lx)
        start, at = 0, None                            # columns that land on the same row go in one blit
        for sx in range(0, w, k):
            y = round((yl + slope * ((sx + k / 2) / k) + top) * k)
            if y != at:
                if at is not None:
                    hd.blit(img, (x0 + start, at), (start, 0, sx - start, h))
                start, at = sx, y
        hd.blit(img, (x0 + start, at), (start, 0, w - start, h))

    def _at_scale(self, g, name):
        """A photo sprite (4 px per lo unit) at the screen's own scale, made once."""
        key = (name, g.scale)
        img = self.fitted.get(key)
        if img is None:
            src = self.ctx.image(name)
            img = src if g.scale == DENSITY else pygame.transform.scale(
                src, (max(1, round(src.get_width() * g.scale / DENSITY)),
                      max(1, round(src.get_height() * g.scale / DENSITY))))
            self.fitted[key] = img
        return img

    def _sofa(self, g):
        r = self.round
        jolt = math.sin(self.clock * 70) * 2.0 * (r.shake / 0.5) if r.shake > 0 else 0.0
        lx, rx = r.lx - 9, r.rx + 9                    # the photographed sofa, arms and all (as drawn before)
        yl, yr = r.y_at(lx) + jolt, r.y_at(rx) + jolt
        T = rules.THICK
        self._shear(g, self._at_scale(g, "divans_%d.png" % self.n), lx, rx, yl, yr, -T - 7)
        cushion = self._at_scale(g, "spilvens.png")    # 15 x 12 lo, leaning on the back
        cw = cushion.get_width() / g.scale
        seat = (rx - lx - 22) / rules.CUSHIONS
        for i in range(r.cushions):
            cx = lx + 11 + (i + 0.5) * seat
            a, b = cx - cw / 2, cx + cw / 2
            ya = yl + (yr - yl) * (a - lx) / (rx - lx)
            yb = yl + (yr - yl) * (b - lx) / (rx - lx)
            self._shear(g, cushion, a, b, ya, yb, -T - 7)
        for x, y, _, _, spin in self.loose:
            g.sprite(cushion, x, y, h=12, angle=spin)
        if r.cat_on and not self.fled:
            cx, cy = r.cat_xy()
            leap = math.sin(self.hop / 0.5 * math.pi) * 8 if self.hop > 0 else 0.0
            self._cat(g, cx, cy - 7 + jolt - leap, sit=abs(r.tilt) <= rules.CAT_HOLD, face=-1 if r.tilt > 0 else 1)
        elif self.stray:
            self._cat(g, self.stray[0], FLOOR, sit=False, face=self.stray[1])

    def _cat(self, g, x, y, sit, face):
        """The photographed cat, feet at (x, y). Sitting when the sofa is level, walking
        (or hanging on) when it is not."""
        if sit:
            g.sprite(self.ctx.image("kakis_sez.png"), x, y + 0.5, h=16, anchor="midbottom", flip=face < 0)
        else:
            hop = 0.5 * (int(self.clock * 8) % 2)                          # a step
            g.sprite(self.ctx.image("kakis_iet.png"), x, y + 0.5 - hop, h=15, anchor="midbottom", flip=face > 0)

    def _fit(self, g, name, x, top, w, bottom, red):
        """A photo sprite stretched to exactly the box x..x+w, top..bottom (its outline on
        the box's edges), flashing red when hit. Kept by size, so it is scaled once."""
        k = g.scale
        size = (max(1, round(w * k)), max(1, round((bottom - top) * k)))
        key = (name, size, red)
        img = self.fitted.get(key)
        if img is None:
            if len(self.fitted) > 48:
                self.fitted.clear()
            img = pygame.transform.scale(self.ctx.image(name), size)
            if red:
                img = img.copy()
                img.fill((255, 96, 96, 255), special_flags=pygame.BLEND_RGBA_MULT)
            self.fitted[key] = img
        g.hd.blit(img, (round(x * k), round(top * k)))

    def _things(self, g):
        """Everything in the way, on the hd layer in front of the players."""
        r, k, hd, pal = self.round, g.scale, g.hd, g.pal

        def box(x, y, w, h, col):
            pygame.draw.rect(hd, col, pygame.Rect(round(x * k), round(y * k), round(w * k), round(h * k)))
        for th in r.things:
            x, w = th.x, th.w
            red = th.hit and int(self.clock * 12) % 2 == 0
            ink = pal.carmine if red else pal.balsam
            if th.kind == "LAMPA":
                box(x + w / 2 - 0.5, CEIL, 1, th.top - CEIL - 8, ink)
                self._fit(g, "lampa.png", x - 1, th.top - 9, w + 2, th.top, red)
            elif th.kind == "CAURULE":
                box(x - 1, CEIL, w + 2, th.top - CEIL, ink)
                box(x, CEIL, w, th.top - CEIL - 1, pal.concrete)
                box(x + 2, CEIL, 2, th.top - CEIL - 1, pal.lite(pal.concrete, 0.4))
                box(x - 3, th.top - 6, w + 6, 5, pal.dark(pal.brick, 0.2))
            elif th.kind == "VELA":
                box(x - 4, CEIL + 6, w + 8, 1, ink)
                cols = (pal.plaster, pal.tram, pal.carmine, pal.plaster)
                for i in range(4):
                    px = x + i * w / 4
                    drop = (th.top - CEIL - 7) * (1.0 if i % 2 == 0 else 0.7)
                    box(px, CEIL + 7, w / 4 - 1, drop, ink)
                    box(px + 1, CEIL + 7, w / 4 - 3, drop - 1, cols[i])
            elif th.kind == "KASTES":
                self._fit(g, "kastes.png", x, th.bottom, w, FLOOR, red)
            elif th.kind == "RATI":
                self._fit(g, "rati.png", x, th.bottom, w, FLOOR, red)
            elif th.kind == "RITENIS":                                     # stood up on its back wheel
                self._fit(g, "ritenis.png", x, th.bottom, w, FLOOR, red)
            elif th.kind == "DURVIS":
                frame = pal.dark(pal.brick, 0.35)
                box(x - 1, CEIL, w + 2, th.top - CEIL + 1, ink)
                box(x, CEIL, w, th.top - CEIL, frame)
                box(x - 1, th.bottom - 1, w + 2, FLOOR - th.bottom + 1, ink)
                box(x, th.bottom, w, FLOOR - th.bottom, frame)

    def _hud(self, g):
        r, pal, t = self.round, g.pal, self.ctx.t
        ink, shadow = pal.plaster, pal.balsam
        g.text(t("hud.score", n=r.score), 4, 2, ink, shadow=shadow, layer="hd", scale=self.fx.bump_scale("score"))
        if self.ctx.record and self.n == 1:
            g.text(t("hud.record", n=self.ctx.record), W - 4, 2, pal.amber, align="right", shadow=shadow, layer="hd")
        if r.phase != "READY":
            g.text(t("hud.floor", n=r.floor), W / 2, 2, pal.amber, align="center", shadow=shadow, layer="hd",
                   scale=self.fx.bump_scale("floor", amount=0.5, secs=0.4))
            bar = BAR                                                      # how far up the house we are
            done = min(1.0, r.climb / (rules.FLOORS * rules.FLOOR_S))
            if r.houses:                                                   # which house of the day this is
                g.text(t("hud.house", n=r.houses + 1), W / 2, 19, ink, align="center", shadow=shadow, layer="hd")
            pygame.draw.rect(g.lo, pal.balsam, (W / 2 - bar / 2 - 1, 13, bar + 2, 5))
            pygame.draw.rect(g.lo, pal.amber, (W / 2 - bar / 2, 14, bar * done, 3))
            for i in range(1, rules.FLOORS):
                pygame.draw.rect(g.lo, pal.balsam, (W / 2 - bar / 2 + bar * i / rules.FLOORS, 14, 1, 3))
            if r.mult > 1 and r.phase == "PLAY":
                g.text(f"X{r.mult}", 4, 13, pal.amber, shadow=shadow, layer="hd")
        if r.phase == "READY":
            g.text(t("hud.ready"), W / 2, 110, pal.amber, align="center", shadow=shadow, layer="hd")
            g.text(t("hud.how1_two" if self.n == 2 else "hud.how1"), W / 2, 124, ink, align="center", shadow=shadow,
                   layer="hd")
            g.text(t("hud.how2"), W / 2, 136, ink, align="center", shadow=shadow, layer="hd")
        if self.note[1] > 0:
            end = r.phase == "END"
            big = end and g.text_width(self.note[0], 2) < W - 8
            s = 2 if big else 1
            w, k = g.text_width(self.note[0], s), g.scale                  # a plate on the hd layer, over the
            pygame.draw.rect(g.hd, pal.balsam, (round((W / 2 - w / 2 - 3) * k), round((126 - s) * k),   # carrier
                                                round((w + 6) * k), round((10 * s + 1) * k)))         # and the things
            g.text(self.note[0], W / 2, 126, self.note[2], scale=s, align="center", shadow=shadow, layer="hd")
        if self.watchers and r.cheer_ready and r.cushions < rules.CUSHIONS and int(self.clock * 2) % 4:
            g.text(t("crowd.hint"), W / 2, FLOOR - 14, ink, align="center", shadow=shadow, layer="hd")
