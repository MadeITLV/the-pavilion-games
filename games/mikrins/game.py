"""Mikriņš as an engine plug-in. rules.py holds the game; this file reads the
steering wheel the player holds in the air and draws the street from behind
the minibus."""
import math

import pygame
from rbg import Game, Result

from . import rules
from .rules import Round

W, H = 320, 180
HOR, BASE = 60, 166                 # the horizon and where z = 0 sits on the screen
ROAD = 150                          # half the street's width in pixels at z = 0
DEPTH = 1.6                         # how fast things shrink with distance
SKIN = (232, 190, 160)
COBBLE = ((112, 108, 104), (104, 100, 97))
HOUSES = ((176, 132, 84), (124, 146, 122), (188, 170, 128), (150, 96, 80), (116, 132, 150))
CARS = ((188, 60, 52), (226, 190, 80), (96, 150, 120), (236, 230, 214))


def scale_at(z):
    return 1.0 / (1.0 + DEPTH * max(z, -0.25))


class Mikrins(Game):
    def start(self, ctx):
        self.ctx = ctx
        self.round = Round(rng=ctx.rng, flow=getattr(ctx, "flow", None))
        self.fx = ctx.fx
        self.clock = 0.0
        self.cam = 0.0
        self.watchers = 0
        self.note = ("", 0.0, ctx.pal.plaster)
        self.loose = []                                # [x, y, vx, vy]: hubcaps rolling away
        self.wheel = 0.0                               # the wheel on the dashboard, eased
        self.last_dist = 0.0
        self.puff = 0.0                                # seconds to the next puff of exhaust
        self.jolt = 0.0                                # the bus jumps on a bump, settles back
        self.door = 0.0                                # the door light after a pickup

    def format_score(self, n):
        return str(n)

    # ------------------------------------------------------------ update
    def sx(self, x, z):
        return W / 2 + (x - self.cam) * ROAD * scale_at(z)

    @staticmethod
    def sy(z):
        return HOR + (BASE - HOR) * scale_at(z)

    def update(self, dt, inp):
        r, t, pal, fx = self.round, self.ctx.t, self.ctx.pal, self.fx
        self.clock += dt
        crowd = getattr(inp, "crowd", None)
        self.watchers = crowd.count if crowd else 0
        if crowd and (crowd.cheered or crowd.jumps):
            r.cheer()
        steer = inp.value("STURE")
        r.update(dt, steer)
        self.wheel += (steer - self.wheel) * min(1.0, dt * 12)
        self.cam += (r.x * 0.55 - self.cam) * min(1.0, dt * 6)
        bus_x = self.sx(r.x, 0)
        moved = r.dist - self.last_dist
        self.last_dist = r.dist
        self.jolt = max(0.0, self.jolt - dt * 3)
        self.door = max(0.0, self.door - dt)
        if r.phase == "DRIVE" and moved > 0:                   # exhaust from the pipe, more when going hard
            self.puff -= dt
            if self.puff <= 0:
                self.puff = 0.09 if r.green > 0 else 0.16
                fx.burst(bus_x - 26, BASE + 2, pal.lite(pal.concrete, 0.25), n=1, speed=14, life=0.7,
                         size=1.5, gravity=-18, spread=0.8, angle=math.pi * 0.85, fade_to=pal.lite(pal.tram, 0.4))
            if r.green > 0 and int(self.clock * 30) % 3 == 0:  # the green wave: the kerbs fly by
                for side in (-1, 1):
                    fx.burst(self.sx(side * 0.98, 0.15), self.sy(0.15), pal.lite(pal.verdigris, 0.3), n=1,
                             speed=60, life=0.25, size=1, gravity=0, spread=0.2,
                             angle=math.pi / 2 + side * 0.9)

        for kind, x, info in r.events:
            if kind == "pickup":
                door = 22 if x > 0 else -22
                fx.good(bus_x + door, BASE - 34, t("say.pickup", points=info["points"]), pal.amber)
                self.ctx.sound("coin", 0.8)
                self.ctx.combo_sound(info["streak"], 0.5)
                self.ctx.sound("bell", 0.35, pitch=5)          # the door chime
                self.door = 0.6
                fx.ring(bus_x + door, BASE - 20, 3, 18, pal.amber, 0.3)
                fx.bump("score")
            elif kind == "left_behind":
                fx.pop(t("say.left"), W - 40 if x > 0 else 40, BASE - 30, pal.plaster, 1.0, rise=10)
                self.ctx.sound("miss", 0.4)
            elif kind == "bump":
                fx.bad(bus_x, BASE - 30, t("say.bump"))
                fx.shake(0.2)
                self.ctx.sound("thud", 0.9)
                self.jolt = 1.0
                fx.dust(bus_x, BASE + 4, n=10, color=pal.dark(pal.concrete, 0.1), width=34)
                fx.burst(bus_x, BASE - 2, pal.dark(pal.daugava, 0.3), n=6, speed=50, life=0.4, size=1, gravity=220)
                if info["lost"]:
                    fx.pop(t("say.out"), bus_x, BASE - 46, pal.plaster, 1.0, life=1.4)
            elif kind == "crash":
                fx.bad(bus_x, BASE - 30, t("say.free" if info["free"] else "say.crash"))
                fx.shake(0.35)
                self.ctx.sound("hurt", 0.9)
                self.ctx.sound("crunch", 0.6)
                self.jolt = 1.0
                fx.hitstop(0.06)
                fx.sparks(bus_x + (16 if r.x < x else -16), BASE - 20, pal.amber, 10, 110)
                fx.shards(bus_x, BASE - 24, pal.plaster, 5, 70)
                if not info["free"]:
                    self.loose.append([bus_x, BASE - 4, 70.0 if r.x < x else -70.0, -90.0])
                    self.ctx.sound("tink", 0.8)
            elif kind == "wreck":
                fx.bad(bus_x, BASE - 30, t("say.crash"))
                fx.shake(0.6)
                fx.hitstop(0.12)
                fx.flash(pal.white, 0.12, 120)
                fx.sparks(bus_x, BASE - 24, pal.amber, 16, 140)
                fx.shards(bus_x, BASE - 24, pal.plaster, 10, 90)
                self.jolt = 1.0
                self.ctx.sound("crunch", 0.9)
                self.ctx.sound("hurt", 1.0)
            elif kind == "near":
                fx.pop(t("say.near", points=info["points"]), bus_x, BASE - 44, pal.plaster, 1.0, rise=12)
                self.ctx.sound("swish", 0.6)
                self.ctx.sound("honk", 0.45)                   # the other driver lets you know
                fx.burst(bus_x, BASE - 30, pal.plaster, n=6, speed=90, life=0.25, size=1, gravity=0,
                         spread=0.5, angle=math.pi if x > r.x else 0.0)
        for key, f in r.messages:
            if key == "go":
                self.note = (t("say.go"), 1.2, pal.amber)
                self.ctx.sound("go", 0.6)
            elif key == "far":
                fx.banner(t("say.far"), pal.amber, 2.0, 1.4, y=40)
                self.ctx.sound("bell", 0.5, pitch=3)
            elif key == "green":
                fx.banner(t("say.green"), pal.verdigris, 2.0, 1.6, y=40)
                self.ctx.sound("power", 0.8)
            elif key == "last_stop":
                self.note = (t("say.last_stop", points=f["points"]), 9.0, pal.amber)
                fx.confetti()
                self.ctx.sound("fanfare")
            elif key == "wreck":
                self.note = (t("say.wreck"), 9.0, pal.carmine)
                self.ctx.sound("lose")
        self.note = (self.note[0], self.note[1] - dt, self.note[2])
        if r.phase == "DRIVE" and r.left < 10 and r.left + dt >= 10:
            self.ctx.music(hurry=True)
        for c in self.loose:
            c[3] += 380 * dt
            c[0] += c[2] * dt
            c[1] += c[3] * dt
            if c[1] > BASE + 6 and c[3] > 0:
                c[1], c[3] = BASE + 6, -c[3] * 0.5
        self.loose = [c for c in self.loose if -10 < c[0] < W + 10]

        if r.done:
            return self._result()
        return None

    def _result(self, **more):
        res = self.round.result()
        return Result(res["score"], detail=dict(res["details"], **more), title=self.ctx.t("rank." + res["rank"]))

    def abort(self):
        return self._result(left_early=True)

    # ------------------------------------------------------------ drawing
    def draw(self, g):
        self._street(g)
        for th in sorted(self.round.things, key=lambda th: -th.z):
            if th.z > -0.1:
                self._thing(g, th)
        self._bus(g)
        self._hud(g)

    def _quad(self, lo, col, x0, x1, z0, z1):
        """A piece of street between two distances."""
        pygame.draw.polygon(lo, col, [(self.sx(x0, z0), self.sy(z0)), (self.sx(x1, z0), self.sy(z0)),
                                      (self.sx(x1, z1), self.sy(z1)), (self.sx(x0, z1), self.sy(z1))])

    def _street(self, g):
        lo, pal, r = g.lo, g.pal, self.round
        green = r.green > 0
        sky = pal.lite(pal.tram, 0.55)
        lo.fill(sky)
        pygame.draw.rect(lo, pal.lite(sky, 0.12), (0, 22, W, 16))                            # paler toward the horizon
        pygame.draw.rect(lo, pal.lite(pal.amber, 0.75), (0, 38, W, HOR - 52))
        pygame.draw.rect(lo, pal.lite(pal.amber, 0.6), (0, HOR - 14, W, 14))                 # the low sun
        sun_x = 236 - self.cam * 6
        pygame.draw.circle(lo, pal.lite(pal.amber, 0.45), (round(sun_x), HOR - 10), 12)
        pygame.draw.circle(lo, pal.lite(pal.amber, 0.8), (round(sun_x), HOR - 10), 8)
        clouds = self.ctx.image("makoni.png")                                              # photographed clouds
        clouds.set_alpha(90)
        cw = clouds.get_width()
        off = -int(self.clock * 3 + self.cam * 20) % cw
        lo.blit(clouds, (off - cw, 0))
        lo.blit(clouds, (off, 0))
        skyline = pal.dark(pal.daugava, 0.1)                                               # Old Riga far ahead
        shift = -self.cam * 12
        for x, w, h in ((40, 26, 10), (78, 14, 16), (120, 30, 9), (176, 18, 13), (214, 34, 8), (262, 16, 12)):
            pygame.draw.rect(lo, skyline, (x + shift, HOR - h, w, h))
        for x, h in ((85, 34), (185, 26)):                                                 # two spires
            pygame.draw.polygon(lo, skyline, [(x + shift - 3, HOR - 14), (x + shift + 3, HOR - 14), (x + shift, HOR - h)])
        pygame.draw.rect(lo, pal.dark(pal.concrete, 0.12), (0, HOR, W, H - HOR))             # pavements
        far = 6.0
        step = 0.3
        off = r.dist % (step * 2)
        z = -0.25 - off
        k = 0
        while z < far:                                                                     # cobbles in bands
            a, b = max(z, -0.25), min(z + step, far)
            if b > a:
                self._quad(lo, COBBLE[k % 2], -1.0, 1.0, a, b)
            z += step
            k += 1
        for x in (-1.0, 1.0):                                                              # kerbs
            self._quad(lo, pal.plaster, x - 0.03, x + 0.03, -0.25, far)
        for x in (rules.RAILS - 0.07, rules.RAILS + 0.07):                                  # tram rails
            self._quad(lo, pal.dark(pal.concrete, 0.5), x - 0.012, x + 0.012, -0.25, far)
        z = -0.25 - (r.dist % 0.6)
        while z < far:                                                                     # lane dashes
            for x in (0.09, 0.51):
                self._quad(lo, pal.plaster, x - 0.012, x + 0.012, max(z, -0.25), min(z + 0.22, far))
            z += 0.6
        # houses and lamp posts go by on both sides, far to near
        gap = 0.7
        first = r.dist // gap
        for i in range(9, -2, -1):
            n = int(first) + i
            z = n * gap - r.dist
            if z < -0.3:
                continue
            s = scale_at(z)
            for side in (-1, 1):
                col = HOUSES[(n * 3 + (side > 0)) % len(HOUSES)]
                w, h = 150 * s, (58 + (n * 7 + side) % 3 * 16) * s
                x = self.sx(side * 1.42, z)
                rect = pygame.Rect(x if side > 0 else x - w, self.sy(z) - h, w, h)
                pygame.draw.rect(lo, pal.dark(col, 0.25), rect)
                pygame.draw.rect(lo, col, rect.inflate(-max(1, 2 * s), 0))
                for wx in range(3):                                                       # windows
                    wr = pygame.Rect(rect.x + (16 + wx * 44) * s, rect.y + 12 * s, 18 * s, 20 * s)
                    pygame.draw.rect(lo, pal.amber if (n + wx + side) % 4 == 0 else pal.daugava, wr)
                pygame.draw.rect(lo, pal.dark(col, 0.45), (rect.x, rect.y - 3 * s, rect.w, max(1, 4 * s)))
                if s > 0.3:                                                               # a door and a chimney up close
                    dx = rect.x + (rect.w - 24 * s if side < 0 else 6 * s)
                    pygame.draw.rect(lo, pal.dark(col, 0.5), (dx, rect.bottom - 22 * s, 16 * s, 22 * s))
                    pygame.draw.rect(lo, pal.dark(col, 0.35), (rect.x + rect.w * 0.6, rect.y - 12 * s, 8 * s, 10 * s))
                if n % 2 == 0:                                                            # a lamp post
                    px = self.sx(side * 1.1, z)
                    pygame.draw.rect(lo, pal.balsam, (px, self.sy(z) - 64 * s, max(1, 2 * s), 64 * s))
                    pygame.draw.rect(lo, pal.verdigris if green else pal.amber,
                                     (px - side * 6 * s - 2 * s, self.sy(z) - 66 * s, 6 * s, max(1, 3 * s)))

    def _thing(self, g, th):
        lo, pal = g.lo, g.pal
        s = scale_at(th.z)
        x, y = self.sx(th.x, th.z), self.sy(th.z)
        if th.aside:                                               # pulled over for the green wave
            x += (1 if th.x > 0 else -1) * min(1.0, th.aside * 2.5) * 0.6 * ROAD * s
        if th.kind == "BEDRE":
            w = th.half * 2 * ROAD * s
            pygame.draw.ellipse(lo, pal.balsam, (x - w / 2, y - 4 * s, w, max(2, 9 * s)))
            pygame.draw.ellipse(lo, pal.dark(pal.daugava, 0.3), (x - w / 2 + 2 * s, y - 2 * s, w - 4 * s, max(1, 5 * s)))
        elif th.kind == "ZIGULIS":
            w, h = th.half * 2 * ROAD * s, 30 * s
            col = CARS[th.paint % len(CARS)]
            pygame.draw.rect(lo, pal.balsam, (x - w / 2 - 1, y - h - 1, w + 2, h + 1))
            pygame.draw.rect(lo, col, (x - w / 2, y - h * 0.62, w, h * 0.62 - 3 * s))        # the boot
            pygame.draw.rect(lo, pal.dark(col, 0.2), (x - w * 0.42, y - h, w * 0.84, h * 0.42))  # the roof
            pygame.draw.rect(lo, pal.lite(pal.tram, 0.5), (x - w * 0.36, y - h * 0.92, w * 0.72, h * 0.28))
            for side in (-1, 1):
                pygame.draw.rect(lo, pal.carmine, (x + side * w * 0.36 - 3 * s, y - h * 0.5, 6 * s, 4 * s))
                pygame.draw.rect(lo, pal.balsam, (x + side * w * 0.38 - 3 * s, y - 4 * s, 6 * s, 4 * s))
            pygame.draw.rect(lo, pal.plaster, (x - 6 * s, y - h * 0.3, 12 * s, 4 * s))       # number plate
        elif th.kind == "TRAMVAJS":
            w, h = th.half * 2 * ROAD * s, 56 * s
            pygame.draw.rect(lo, pal.balsam, (x - w / 2 - 1, y - h - 1, w + 2, h + 1))
            pygame.draw.rect(lo, pal.plaster, (x - w / 2, y - h, w, h * 0.5))
            pygame.draw.rect(lo, pal.tram, (x - w / 2, y - h * 0.5, w, h * 0.5 - 3 * s))
            pygame.draw.rect(lo, pal.daugava, (x - w * 0.38, y - h * 0.88, w * 0.76, h * 0.3))
            pygame.draw.rect(lo, pal.amber, (x - 4 * s, y - h * 0.42, 8 * s, 5 * s))
            pygame.draw.line(lo, pal.balsam, (x, y - h), (x, y - h - 14 * s), max(1, round(2 * s)))
            pygame.draw.line(lo, pal.balsam, (x - 10 * s, y - h - 14 * s), (x + 10 * s, y - h - 14 * s), 1)
            for side in (-1, 1):
                pygame.draw.rect(lo, pal.carmine, (x + side * w * 0.38 - 2 * s, y - h * 0.2, 4 * s, 4 * s))
        elif th.kind == "LAUDIS":
            px = self.sx(1.04 * th.side, th.z)                       # the stop sign they stand at
            pygame.draw.rect(lo, pal.balsam, (px, y - 40 * s, max(1, 2 * s), 40 * s))
            pygame.draw.rect(lo, pal.tram, (px - 5 * s, y - 50 * s, 12 * s, 10 * s))
            pygame.draw.rect(lo, pal.plaster, (px - 3 * s, y - 48 * s, 8 * s, 6 * s))
            for i in range(th.n):
                px = self.sx((1.1 + i * 0.09) * th.side, th.z)
                self._person(lo, pal, px, y, s, wave=int(self.clock * 6 + i) % 2 == 0,
                             shirt=(pal.carmine, pal.verdigris, pal.amber)[(i + int(th.x * 10 + th.n)) % 3])

    @staticmethod
    def _person(lo, pal, x, y, s, wave, shirt):
        u = max(1.0, 4.5 * s)
        pygame.draw.rect(lo, pal.balsam, (x - 2 * u, y - 5 * u, 1.6 * u, 5 * u))
        pygame.draw.rect(lo, pal.balsam, (x + 0.4 * u, y - 5 * u, 1.6 * u, 5 * u))
        pygame.draw.rect(lo, shirt, (x - 2.5 * u, y - 11 * u, 5 * u, 6 * u))
        pygame.draw.rect(lo, SKIN, (x - 1.5 * u, y - 14 * u, 3 * u, 3 * u))
        pygame.draw.rect(lo, shirt, (x - 4 * u, y - (15 if wave else 13) * u, 1.5 * u, 5 * u))   # the arm that waves

    def _bus(self, g):
        lo, pal, r = g.lo, g.pal, self.round
        x = self.sx(r.x, 0)
        if r.stun > 0 and int(self.clock * 16) % 2 == 0:
            x += 2
        w, h = rules.BUS_HALF * 2 * ROAD, 44
        y = BASE + 6
        if r.phase == "DRIVE":                                                             # cobbles rattle the bus
            y -= int(r.dist * 18) % 2
        y -= round(math.sin(self.jolt * math.pi) * 5 * self.jolt)
        lean = self.wheel * 3
        body = pal.plaster
        pygame.draw.ellipse(lo, pal.dark(pal.concrete, 0.5), (x - w / 2 - 2, y - 4, w + 4, 8))
        for side in (-1, 1):                                                               # wheels, hubcaps
            pygame.draw.rect(lo, pal.balsam, (x + side * (w / 2 - 5) - 4, y - 8, 8, 8))
        pts = [(x - w / 2, y - 5), (x + w / 2, y - 5), (x + w / 2 - 2 + lean, y - h), (x - w / 2 + 2 + lean, y - h)]
        pygame.draw.polygon(lo, pal.balsam, [(px + dx, py + dy) for (px, py), (dx, dy) in
                                             zip(pts, ((-1, 1), (1, 1), (1, -1), (-1, -1)))])
        pygame.draw.polygon(lo, body, pts)
        pygame.draw.rect(lo, pal.amber, (x - w / 2 + 1, y - 19, w - 2, 5))                   # the stripe
        win = pygame.Rect(x - w / 2 + 5 + lean * 0.7, y - h + 5, w - 10, 14)
        pygame.draw.rect(lo, pal.balsam, win.inflate(2, 2))
        pygame.draw.rect(lo, pal.daugava, win)
        heads = min(6, r.aboard)                                                           # heads in the back window
        for i in range(heads):
            hx = win.x + 3 + i * (win.w - 6) / 6
            bob = 1 if (int(self.clock * 5) + i) % 3 == 0 else 0
            pygame.draw.rect(lo, SKIN, (hx, win.bottom - 7 - bob, 4, 5))
            pygame.draw.rect(lo, pal.balsam, (hx, win.bottom - 8 - bob, 4, 2))
        for side in (-1, 1):                                                               # tail lights
            hard = r.stun > 0
            pygame.draw.rect(lo, pal.lite(pal.carmine, 0.35) if hard else pal.carmine, (x + side * (w / 2 - 4) - 2, y - 13, 4, 5))
            if hard:
                pygame.draw.rect(lo, pal.lite(pal.carmine, 0.7), (x + side * (w / 2 - 4) - 1, y - 12, 2, 2))
            if self.wheel * side > 0.45 and int(self.clock * 4) % 2 == 0:              # the indicator on the side it turns to
                pygame.draw.rect(lo, pal.amber, (x + side * (w / 2 - 4) - 2, y - 8, 4, 2))
        pygame.draw.rect(lo, pal.dark(pal.concrete, 0.3), (x - w / 2 + 2, y - 6, w - 4, 2))  # the bumper
        if self.door > 0:                                                                  # the door light, front right
            pygame.draw.rect(lo, pal.lite(pal.amber, 0.4), (x + w / 2 - 3, y - h + 6, 2, 6))
        pygame.draw.rect(lo, pal.balsam, (x - 9, y - 12, 18, 6))                            # the route plate
        g.text("M", x - 8, y - 12, pal.amber)
        for cx, cy, _, _ in self.loose:
            pygame.draw.circle(lo, pal.balsam, (int(cx), int(cy)), 4)
            pygame.draw.circle(lo, pal.concrete, (int(cx), int(cy)), 3)

    def _hud(self, g):
        r, pal, t = self.round, g.pal, self.ctx.t
        ink, shadow = pal.plaster, pal.balsam
        g.text(t("hud.score", n=r.score), 4, 2, ink, shadow=shadow, layer="hd", scale=self.fx.bump_scale("score"))
        if self.ctx.record:
            g.text(t("hud.record", n=self.ctx.record), W - 4, 2, pal.amber, align="right", shadow=shadow, layer="hd")
        if r.phase != "READY":
            g.text(t("hud.aboard", n=r.aboard), 4, 13, pal.amber, shadow=shadow, layer="hd")
            for i in range(rules.HUBCAPS):                                                 # hubcaps left
                on = i < r.hubcaps
                pygame.draw.circle(g.lo, pal.balsam, (W - 10 - i * 12, 18), 5)
                pygame.draw.circle(g.lo, pal.concrete if on else pal.dark(pal.concrete, 0.6), (W - 10 - i * 12, 18), 4)
                if on:
                    pygame.draw.circle(g.lo, pal.plaster, (W - 10 - i * 12, 18), 1)
        if r.phase == "DRIVE":
            low = r.left <= 10
            g.text(t("hud.time", s=int(math.ceil(r.left))), W / 2, 2, pal.amber if low else ink, align="center",
                   shadow=shadow, layer="hd")
        # the wheel in the player's hands, bottom right (the engine's help box is bottom left)
        cx, cy, rad = W - 22, H - 20, 12
        pygame.draw.circle(g.lo, pal.balsam, (cx, cy), rad + 1)
        pygame.draw.circle(g.lo, pal.dark(pal.concrete, 0.3), (cx, cy), rad)
        pygame.draw.circle(g.lo, pal.dark(pal.concrete, 0.12), (cx, cy), rad - 3)
        a = self.wheel * math.radians(70)
        for da in (0.0, math.pi * 0.75, -math.pi * 0.75):
            pygame.draw.line(g.lo, pal.dark(pal.concrete, 0.3) if da else pal.amber, (cx, cy),
                             (cx + math.sin(a + da) * (rad - 1), cy - math.cos(a + da) * (rad - 1)), 2)
        if r.phase == "READY":
            g.text(t("hud.ready"), W / 2, 30, pal.amber, align="center", shadow=shadow, layer="hd")
            g.text(t("hud.how1"), W / 2, 44, ink, align="center", shadow=shadow, layer="hd")
            g.text(t("hud.how2"), W / 2, 56, ink, align="center", shadow=shadow, layer="hd")
        if self.note[1] > 0:
            end = r.phase == "END"
            big = end and g.text_width(self.note[0], 2) < W - 8
            g.text(self.note[0], W / 2, 34, self.note[2], scale=2 if big else 1, align="center", shadow=shadow,
                   layer="hd")
        if self.watchers and r.cheer_ready and int(self.clock * 2) % 4:
            g.text(t("crowd.hint"), W / 2, H - 12, ink, align="center", shadow=shadow, layer="hd")
