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
FACADES = 5                         # fasade_N.png, photographed house fronts at 2 px per lo unit
PAINTS = 4                          # zigulis_N.png, the same old sedan in four paints
BUS_WINDOW = (16.5, 3.6, 26.0, 12.5)   # the rear window in the minibus picture, lo units from its top left
BUS_LIGHTS = ((12, 21, 7, 10), (43, 20, 2, 10))   # its tail lights, left and right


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
        self.lo_cache = {}                             # (name, size) -> lo surface: houses, stop plates
        self.bus_cache = {}                            # (hd scale, lean step) -> the minibus, leaning
        self.later = []                                # [seconds, what, n]: the last stop's tally, in beats
        self.last_sec = None                           # the whole second the countdown last showed
        self.cap_flash = 0.0                           # seconds the hubcap just lost still blinks in the HUD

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
                    self.cap_flash = 0.9                               # the HUD hubcap it was blinks out
                    cx, cy = self._cap_xy(info["hubcaps"])
                    fx.ring(cx, cy, 3, 14, pal.carmine, 0.4)
                    if info["hubcaps"] == 0:                           # the next crash ends the shift: say so, once
                        fx.banner(t("say.last"), pal.carmine, 2.0, 1.6, y=64)
                        self.ctx.sound("count", 0.6, pitch=-5)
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
                self._last_stop(f, bus_x)
            elif key == "wreck":
                self.note = (t("say.wreck"), 9.0, pal.carmine)
                self.ctx.sound("lose")
        self.note = (self.note[0], self.note[1] - dt, self.note[2])
        if r.phase == "DRIVE" and r.left < 10 and r.left + dt >= 10:
            self.ctx.music(hurry=True)
        sec = math.ceil(r.left)
        if r.phase == "DRIVE" and sec != self.last_sec:                  # the last five seconds tick down
            self.last_sec = sec
            if 0 < sec <= 5:
                self.ctx.sound("tick" if sec > 1 else "count", 0.6)
                fx.bump("time")
        self.cap_flash = max(0.0, self.cap_flash - dt)
        for item in self.later:                                            # the last stop's tally, a beat at a time
            item[0] -= dt
        due = [item for item in self.later if item[0] <= 0]
        self.later = [item for item in self.later if item[0] > 0]
        for _, what, n in due:
            if what == "out":                                              # a passenger hops off at the back
                fx.pop(f"+{rules.DELIVER}", bus_x + (-24, 24, -8, 8)[n % 4], BASE - 40 - 4 * (n % 2), pal.plaster,
                       1.0, life=0.7, rise=16)
                self.ctx.sound("pop", 0.4, pitch=n % 6)
            elif what == "cap":                                            # every hubcap still on shines and pays
                x, y = self._cap_xy(n)
                fx.ring(x, y, 4, 14, pal.amber, 0.35)
                fx.sparks(x, y, pal.plaster, 5, 50)
                self.ctx.sound("coin", 0.6, pitch=3 * n)
            elif what == "next":                                           # straight off on the next run
                fx.banner(t("say.next", n=n), pal.amber, 2.0, 1.8, y=40)
                self.ctx.sound("go", 0.5)
        if r.phase == "END":                                               # the wreck smokes
            self.puff -= dt
            if self.puff <= 0:
                self.puff = 0.12
                fx.dust(bus_x + 6 * math.sin(self.clock * 7), BASE - 36, n=2, color=pal.dark(pal.concrete, 0.55),
                        width=16)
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

    def _last_stop(self, f, bus_x):
        """The end of a run: a moment for it, a tally in beats, and off again faster."""
        t, pal, fx = self.ctx.t, self.ctx.pal, self.fx
        fx.banner(t("say.last_stop"), pal.amber, 3.0, 1.8, y=40)
        fx.pop(f"+{f['points']}", 44, 30, pal.amber, 1.6, life=1.6, rise=6)     # under the takings it joins
        fx.confetti(n=70)
        fx.flash(pal.amber, 0.25, 80)
        fx.ring(bus_x, BASE - 24, 6, 60, pal.amber, 0.5, 2)
        fx.bump("score")
        self.ctx.sound("fanfare")
        self.ctx.sound("bell", 0.4, pitch=5)                               # the door chime: everybody out
        self.ctx.music(hurry=False)                                        # and off again: the next run
        self.note = ("", 0.0, pal.amber)
        self.door = 1.6
        heads = min(8, f["aboard"])
        self.later = [[0.3 + 0.12 * i, "out", i] for i in range(heads)]
        self.later += [[0.5 + 0.12 * heads + 0.25 * i, "cap", i] for i in range(f["hubcaps"])]
        self.later.append([2.1, "next", f["runs"] + 1])

    @staticmethod
    def _cap_xy(i):
        """The lo middle of the ith hubcap in the HUD."""
        return W - 10 - i * 12, 18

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
        skyline = self.ctx.image("silueta.png")                                            # photographed spires far ahead
        lo.blit(skyline, (round(-20 - self.cam * 12), HOR - skyline.get_height()))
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
                face = (n * 3 + (side > 0)) % FACADES
                img = self._facade(face, (58 + (n * 7 + side) % 3 * 16) * s)
                w, h = img.get_size()
                x = self.sx(side * 1.42, z)
                rect = pygame.Rect(round(x) if side > 0 else round(x) - w, round(self.sy(z)) - h, w, h)
                lo.blit(img, rect)
                roof = max(1, round(3 * s))                                               # the eaves
                pygame.draw.rect(lo, pal.balsam, (rect.x, rect.y - roof, rect.w, roof))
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
        w = th.half * 2 * ROAD * s                                 # what the player steers around, exactly
        if th.kind in ("ZIGULIS", "TRAMVAJS"):                     # its shadow on the cobbles
            pygame.draw.ellipse(lo, pal.dark(pal.concrete, 0.55), (x - w * 0.52, y - 2.5 * s, w * 1.04, max(2, 5 * s)))
        if th.kind == "BEDRE":
            self._photo(g, "bedre.png", x, y + 1 * s, w, "center")
        elif th.kind == "ZIGULIS":
            self._photo(g, f"zigulis_{th.paint % PAINTS}.png", x, y, w)
        elif th.kind == "TRAMVAJS":
            top = self._photo(g, "tramvajs.png", x, y, w)
            pole = (self.ctx.pal.balsam, x, top, x + 12 * s, top - 14 * s)               # the trolley pole
            pygame.draw.line(g.hd, pole[0], (round(pole[1] * g.scale), round(pole[2] * g.scale)),
                             (round(pole[3] * g.scale), round(pole[4] * g.scale)), max(1, round(g.scale * s)))
        elif th.kind == "LAUDIS":
            px = self.sx(1.04 * th.side, th.z)                       # the stop sign they stand at
            pygame.draw.rect(lo, pal.balsam, (px, y - 64 * s, max(1, 2 * s), 64 * s))   # tall, above their heads
            plate = self._plate(20 * s)                               # the photographed "H"
            lo.blit(plate, (round(px + s - plate.get_width() / 2), round(y - 64 * s - plate.get_height() + s)))
            for i in range(th.n):
                px = self.sx((1.1 + i * 0.09) * th.side, th.z)
                self._person(lo, pal, px, y, s, wave=int(self.clock * 6 + i) % 2 == 0,
                             shirt=(pal.carmine, pal.verdigris, pal.amber)[(i + int(th.x * 10 + th.n)) % 3])

    def _photo(self, g, name, x, y, w, anchor="midbottom"):
        """A photo sprite exactly w lo units wide (the engine caches each size it is
        drawn at). Returns the lo y of its top."""
        img = self.ctx.image(name)
        h = w * img.get_height() / img.get_width()
        g.sprite(img, x, y, h=h, anchor=anchor)
        return y - h if anchor == "midbottom" else y - h / 2

    def _scaled(self, name, size):
        """A lo-layer picture at a size, made once per size and kept."""
        key = (name, size)
        out = self.lo_cache.get(key)
        if out is None:
            src = self.ctx.image(name)
            if len(self.lo_cache) > 600:
                self.lo_cache.clear()
            if size[0] < src.get_width() and name.startswith("fasade"):          # big photos shrink smooth
                out = pygame.transform.smoothscale(src, size)
            else:
                out = pygame.transform.scale(src, size)
            self.lo_cache[key] = out
        return out

    def _facade(self, i, h):
        """House front i at height h lo pixels, in size steps of about 4%."""
        step = max(1, round(h / 24))
        h = max(2, round(h / step) * step)
        src = self.ctx.image(f"fasade_{i}.png")
        return self._scaled(f"fasade_{i}.png", (max(2, round(h * src.get_width() / src.get_height())), h))

    def _plate(self, d):
        d = max(3, round(d))
        return self._scaled("pietura.png", (d, d))

    def _hd_rect(self, g, col, x, y, w, h):
        k = g.scale
        pygame.draw.rect(g.hd, col, (round(x * k), round(y * k), max(1, round(w * k)), max(1, round(h * k))))

    def _bus_image(self, g, lean):
        """The minibus picture at the screen's scale, sheared so its roof sits lean lo
        pixels to the side of its wheels; one of 13 steps, each made once."""
        q = max(-6, min(6, round(lean * 2)))
        key = (g.scale, q)
        out = self.bus_cache.get(key)
        if out is None:
            k = g.scale
            src = self.ctx.image("mikrins.png")
            w, h = round(rules.BUS_HALF * 2 * ROAD * k), 44 * k
            base = pygame.transform.scale(src, (w, h))
            pad = 4 * k
            out = pygame.Surface((w + 2 * pad, h), pygame.SRCALPHA, 32)
            band = max(1, k)
            for row in range(0, h, band):
                dx = round(q / 2 * k * (1 - row / h))
                out.blit(base, (pad + dx, row), (0, row, w, band))
            self.bus_cache[key] = out
        return out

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
        k = g.scale
        pygame.draw.ellipse(lo, pal.dark(pal.concrete, 0.5), (x - w / 2 - 2, y - 4, w + 4, 8))
        img = self._bus_image(g, lean)
        left, top = x - w / 2, y - h                                                      # the picture's top left, lo
        g.hd.blit(img, (round(left * k) - 4 * k, round(top * k)))

        def shear(dy):                                                                    # how far a height leans
            return round(lean * 2) / 2 * (1 - dy / h)

        wx, wy, ww, wh = BUS_WINDOW
        heads = min(6, r.aboard)                                                           # heads in the back window
        for i in range(heads):                                                             # beside the route plate
            hx = left + wx + shear(wy + wh) + 11 + i * (ww - 16) / 5
            bob = 1 if (int(self.clock * 5) + i) % 3 == 0 else 0
            self._hd_rect(g, SKIN if i % 2 else pal.dark(SKIN, 0.15), hx, top + wy + wh - 6 - bob, 3, 4)
            self._hd_rect(g, pal.balsam, hx, top + wy + wh - 7 - bob, 3, 1.5)
        self._hd_rect(g, pal.balsam, left + wx + shear(wy) + 1, top + wy + 1, 9, 7)        # the route plate
        g.text("M", left + wx + shear(wy) + 2, top + wy + 1, pal.amber, layer="hd")
        hard = r.stun > 0
        for side, (lx, ly, lw, lh) in zip((-1, 1), BUS_LIGHTS):                            # tail lights
            lx = left + lx + shear(ly)
            if hard:                                                                       # brake lights while stunned
                self._hd_rect(g, pal.lite(pal.carmine, 0.35), lx, top + ly + 1, lw, lh - 3)
                self._hd_rect(g, pal.lite(pal.carmine, 0.7), lx + lw / 2 - 0.5, top + ly + 3, 1, 2)
            if self.wheel * side > 0.45 and int(self.clock * 4) % 2 == 0:              # the indicator on the side it turns to
                self._hd_rect(g, pal.amber, lx, top + ly + lh - 2, lw, 2)
        if self.door > 0:                                                                  # the door light, front right
            self._hd_rect(g, pal.lite(pal.amber, 0.4), left + w - 2 + shear(6), top + 6, 2, 6)
        for cx, cy, _, _ in self.loose:                                                    # hubcaps rolling off, in front
            pygame.draw.circle(g.hd, pal.balsam, (round(cx * k), round(cy * k)), 4 * k)
            pygame.draw.circle(g.hd, pal.concrete, (round(cx * k), round(cy * k)), 3 * k)

    def _hud(self, g):
        r, pal, t = self.round, g.pal, self.ctx.t
        ink, shadow = pal.plaster, pal.balsam
        g.text(t("hud.score", n=r.score), 4, 2, ink, shadow=shadow, layer="hd", scale=self.fx.bump_scale("score"))
        if self.ctx.record:
            g.text(t("hud.record", n=self.ctx.record), W - 4, 2, pal.amber, align="right", shadow=shadow, layer="hd")
        if r.phase != "READY":
            g.text(t("hud.aboard", n=r.aboard), 4, 13, pal.amber, shadow=shadow, layer="hd")
            blink = int(self.clock * 8) % 2 == 0
            bare = r.hubcaps == 0 and r.phase == "DRIVE" and int(self.clock * 3) % 2 == 0     # none left: a warning
            for i in range(rules.HUBCAPS):                                                 # hubcaps left
                on = i < r.hubcaps
                x, y = self._cap_xy(i)
                c = (x * g.scale, y * g.scale)
                rim = pal.carmine if bare or (i == r.hubcaps and self.cap_flash > 0 and blink) else pal.balsam
                pygame.draw.circle(g.hd, rim, c, 5 * g.scale)
                pygame.draw.circle(g.hd, pal.concrete if on else pal.dark(pal.concrete, 0.6), c, 4 * g.scale)
                if on:
                    pygame.draw.circle(g.hd, pal.plaster, c, g.scale)
            if r.runs:                                                                     # which run of the route
                g.text(t("hud.run", n=r.runs + 1), W / 2, 13, ink, align="center", shadow=shadow, layer="hd")
        if r.phase == "DRIVE":
            low = r.left <= 10
            g.text(t("hud.time", s=int(math.ceil(r.left))), W / 2, 2, pal.amber if low else ink, align="center",
                   shadow=shadow, layer="hd", scale=self.fx.bump_scale("time", amount=0.4, secs=0.3))
        # the wheel in the player's hands, bottom right (the engine's help box is bottom left)
        k = g.scale                                                     # on the hd layer, above the traffic
        cx, cy, rad = (W - 22) * k, (H - 20) * k, 12 * k
        pygame.draw.circle(g.hd, pal.balsam, (cx, cy), rad + k)
        pygame.draw.circle(g.hd, pal.dark(pal.concrete, 0.3), (cx, cy), rad)
        pygame.draw.circle(g.hd, pal.dark(pal.concrete, 0.12), (cx, cy), rad - 3 * k)
        a = self.wheel * math.radians(70)
        for da in (0.0, math.pi * 0.75, -math.pi * 0.75):
            pygame.draw.line(g.hd, pal.dark(pal.concrete, 0.3) if da else pal.amber, (cx, cy),
                             (cx + math.sin(a + da) * (rad - k), cy - math.cos(a + da) * (rad - k)), 2 * k)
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
