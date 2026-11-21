"""Jumta balodis: the engine plug-in. Rules live in core.py, this file only
turns engine input into rule input and draws the state."""
import math

import pygame

from rbg import Game, Result

from . import core
from .core import PIGEON_X, ROOF_Y, YARD_Y, W, H

ROOMY = 14.0          # extra pixels of gap in a gate for a beginner, none for a regular
SOUNDS = {            # rule event -> (engine sound, volume); the rest get juice in _react
    "kaija": ("blip", 0.5),
    "publika": ("coin", 0.8),
    "zagle": ("hurt", 0.6),
}
RANKS = ((600, "rank.gailis"), (300, "rank.jumtu"), (100, "rank.pagalma"), (0, "rank.zvirbulis"))


def _h(n: int) -> int:
    """Small stable hash, so the far skyline is the same every frame."""
    n = (n * 2654435761) & 0xFFFFFFFF
    return (n ^ (n >> 15)) & 0xFFFF


class JumtaBalodis(Game):
    def start(self, ctx):
        self.ctx = ctx
        self.r = core.Balodis(seed=ctx.seed or 0)
        self.wind = []                # glide streaks: [x, y, length, age]
        self.wind_t = 0.0
        self.sparkle_t = 0.0
        self.landed = False
        self.sky = None               # the sky's colour, easing from one district's to the next

    # ------------------------------------------------------------------ rules
    def update(self, dt, inp):
        r = self.r
        ev = inp.fired("VICINI")
        flap = ev.strength if ev else None
        was_started = r.started
        presents = {id(p): p for p in r.presents}
        crowd = getattr(inp, "crowd", None)          # people behind the player can send a gift
        self.watchers = crowd.count if crowd else 0
        if crowd and (crowd.cheered or crowd.jumps):
            r.cheer()
        r.update(dt,
                 flap=flap,
                 glide=inp.level("PLANE"),
                 squat=inp.down("TUPIES"))
        self._react(dt, flap, was_started, presents)
        self._ease_sky(dt)
        if r.finished:
            title = next(self.ctx.t(key) for m, key in RANKS if r.metres >= m)
            return Result(r.score, detail=r.details(), title=title)
        return None

    def _crowd_hint(self, g, ready, clock):
        """Tell the people standing behind the player that they can join in."""
        if getattr(self, "watchers", 0) and ready and int(clock * 2) % 4:
            g.text(self.ctx.t("crowd.hint"), 160, 168, self.ctx.pal.plaster, align="center",
                   shadow=self.ctx.pal.balsam, layer="hd")

    def _tell_flow(self, hits=0, misses=0):
        """Tell the engine's dial how the player is doing. Three misses in a row
        and the engine shows the move again in a corner box."""
        flow = getattr(self.ctx, "flow", None)
        if flow is None:
            return
        for _ in range(hits):
            flow.hit()
        for _ in range(misses):
            flow.miss()

    def _react(self, dt, flap, was_started, presents):
        """Turn this frame's rule events and state changes into game feel."""
        r, ctx, fx, pal = self.r, self.ctx, self.ctx.fx, self.ctx.pal
        x, y = PIGEON_X, r.y
        ev = list(r.events)
        self._tell_flow(hits=ev.count("seklina") + ev.count("rajons"), misses=ev.count("cepure") + ev.count("bliks"))
        flow = getattr(ctx, "flow", None)
        if flow is not None:                         # a beginner gets wider gaps between the roofs and the wires
            r.roomy = ROOMY * (1.0 - flow.level)
        for e in r.events:
            if e in SOUNDS:
                name, vol = SOUNDS[e]
                ctx.sound(name, vol)

        if r.started and not was_started:
            self._zone_banner()
        if "vicini" in r.events:                     # a flap: feathers down, air pushed
            s = max(0.0, min(1.0, flap or 0.0))
            ctx.sound("whoosh", 0.15 + 0.3 * s, pitch=round(4 - 6 * s))
            fx.burst(x - 4, y + 3, pal.plaster, n=2 + round(3 * s), speed=25 + 35 * s, life=0.6,
                     size=1.0, gravity=40, spread=1.2, angle=math.pi * 0.6, fade_to=pal.concrete)
            if s > 0.7:
                fx.dust(x - 2, y + 6, n=3, color=pal.plaster, width=6)
        if "davana" in r.events:
            ctx.sound("swish", 0.5)
            fx.burst(x - 4, y + 6, pal.lite(pal.concrete, 0.4), n=4, speed=30, life=0.35, size=1,
                     gravity=0, angle=math.pi / 2, spread=1.4)
        if "paklajs" in r.events:
            ctx.sound("thud", 0.6)
            fx.dust(x, y, n=12, color=pal.concrete, width=18)
            fx.shake(0.12)
        if "rajons" in r.events:
            ctx.sound("bell", 0.6)
            self._zone_banner()

        # a present that landed somewhere other than a car: a small splat
        hit_cars = "zigulis" in r.events
        alive = {id(p) for p in r.presents}
        for pid, p in presents.items():
            if pid not in alive:
                floor = r.floor_at(p.x)
                if not (hit_cars and floor == YARD_Y):
                    fx.burst(p.x, floor - 2, pal.plaster, n=5, speed=35, life=0.4, size=1, gravity=160)

        # everything the rules announced with a position comes through popups
        for px, py, txt, age in r.popups:
            if age != 0.0:
                continue
            if txt == f"+{core.SEED_PTS}":                     # a seed eaten
                n = fx.combo(window=1.2)
                ctx.sound("pop", 0.45)
                ctx.combo_sound(n, 0.5)
                fx.burst(px, py + 8, pal.amber, n=6, speed=45, life=0.4, size=1, gravity=60)
                fx.ring(px, py + 8, 2, 9, pal.plaster, 0.22)
                fx.pop(txt, px, py, pal.plaster)
                if n >= 3:
                    fx.pop(f"X{n}", px + 12, py - 8, pal.amber, scale=1.0 + min(n, 8) * 0.08, life=0.7)
                fx.bump("score")
            elif txt == f"+{core.CAR_PTS}":                    # bullseye on a clean Zhiguli
                ctx.sound("fanfare", 0.6)
                ctx.sound("splash", 0.5)
                fx.good(px, YARD_Y - 10, None, pal.amber)
                fx.burst(px, YARD_Y - 12, pal.plaster, n=14, speed=60, life=0.6, gravity=200)
                fx.shake(0.15)
                fx.pop(txt, px, py, pal.amber, scale=1.6, life=1.1)
            elif txt == "LAIME":                                # the chimney sweep's luck
                ctx.sound("chime", 0.7)
                ctx.sound("power", 0.4)
                fx.sparks(x, y, pal.amber, 12, 90)
                fx.ring(x, y, 3, 22, pal.amber, 0.4)
                fx.burst(x, y, pal.plaster, n=8, speed=40, life=0.7, size=1, gravity=-20)
                fx.pop(ctx.t("pop.LAIME"), px, py, pal.amber, scale=1.3)
                fx.bump("score")
            elif txt == "USANKA":                               # luck spent: only the hat goes
                ctx.sound("hurt", 0.7)
                ctx.sound("miss", 0.5)
                fx.hitstop(0.06)
                fx.shake(0.3)
                fx.flash(pal.plaster, 0.1, 80)
                fx.burst(x, y, pal.plaster, n=10, speed=70, life=0.8, size=1, gravity=60,
                         fade_to=pal.concrete)
                fx.pop(ctx.t("pop.USANKA"), px, py, pal.carmine, rise=-10)
            else:
                fx.pop(txt if txt.startswith("+") else ctx.t("pop." + txt), px, py, pal.plaster)

        if "bliks" in r.events:                      # the round is over: a real hit
            ctx.sound("lose", 1.0)
            ctx.sound("hurt", 0.8)
            fx.break_combo()
            fx.bad(x, y)
            fx.shake(0.25)
            fx.hitstop(0.12)
            fx.burst(x, y, pal.plaster, n=16, speed=90, life=1.0, size=1, gravity=50,
                     fade_to=pal.concrete)
            if r.crash_by in ("kaija", "kakis"):
                fx.sparks(x + 6, y - 2, pal.white, 8)
        if r.state != "play" and not self.landed and r.y >= r.floor_at(PIGEON_X) - 4.5:
            self.landed = True
            ctx.sound("thud", 0.7)
            fx.dust(x, r.y + 4, n=10, width=16)
            fx.shake(0.15)

        # gliding: faint wind streaks run past the spread wings
        self.wind_t -= dt
        if r.gliding and r.state == "play" and self.wind_t <= 0:
            self.wind_t = 0.06
            k = fx.rng
            self.wind.append([x + 10 + k.random() * 30, y - 10 + k.random() * 20, 6 + k.random() * 8, 0.0])
        for w in self.wind:
            w[0] -= (r.speed * 2.2) * dt
            w[3] += dt
        self.wind = [w for w in self.wind if w[3] < 0.35]
        # luck shines a little while it lasts
        self.sparkle_t -= dt
        if r.luck and r.state == "play" and self.sparkle_t <= 0:
            self.sparkle_t = 0.18
            k = fx.rng
            fx.burst(x + (k.random() - 0.5) * 22, y + (k.random() - 0.5) * 16, pal.amber, n=1,
                     speed=8, life=0.45, size=1, gravity=-15)

    def _ease_sky(self, dt):
        """A new district turns the sky over a few seconds instead of in one frame."""
        pal = self.ctx.pal
        want = {"agenskalns": pal.tram, "tilts": pal.lite(pal.tram, 0.18),
                "vecriga": pal.dark(pal.tram, 0.12)}[self.r.zone]
        if self.sky is None:
            self.sky = want
        k = min(1.0, dt * 0.8)
        self.sky = tuple(c + (w - c) * k for c, w in zip(self.sky, want))

    def _zone_banner(self):
        r, ctx, fx, pal = self.r, self.ctx, self.ctx.fx, self.ctx.pal
        fx.banner(ctx.t("zone." + r.zone), pal.amber, scale=2.0, life=2.5, y=36)
        if r.zone_index > 0:
            fx.pop(ctx.t("zone.rooster"), W // 2, 62, pal.plaster, life=2.5, rise=4)

    # ------------------------------------------------------------------- draw
    def draw(self, g):
        r, pal, lo, ctx = self.r, g.pal, g.lo, self.ctx
        img = ctx.image
        self._backdrop(g)

        # the golden rooster: always ahead, never reached
        rx = 236 + 56 * math.exp(-r.metres / 350.0)
        pygame.draw.polygon(lo, pal.verdigris, [(rx - 7, ROOF_Y), (rx - 4, 96), (rx - 2, 92), (rx, 50),
                                                (rx + 2, 92), (rx + 4, 96), (rx + 7, ROOF_Y)])
        pygame.draw.rect(lo, pal.dark(pal.verdigris), (rx - 5, 96, 10, 3))
        g.sprite(img("gailis.png"), rx, 52, h=20, anchor="midbottom")

        # grannies need a wall to lean out of
        for c in r.carpets:
            wall = pygame.Rect(int(c.x) - 22, int(c.y) - 30, 44, int(ROOF_Y - c.y) + 30)
            pygame.draw.rect(lo, pal.plaster, wall)
            pygame.draw.rect(lo, pal.dark(pal.plaster, 0.2), (wall.x, wall.y, 4, wall.h))
            pygame.draw.rect(lo, pal.brick, (wall.x - 2, wall.y - 4, wall.w + 4, 5))
            for wy in range(wall.y + 8, int(ROOF_Y) - 12, 22):
                for wx in (wall.x + 8, wall.x + 28):
                    if abs(wy - (c.y - 10)) > 16:
                        pygame.draw.rect(lo, pal.daugava, (wx, wy, 8, 10))

        self._ground(g)

        # wires sag down to each gate, with the washing on the lowest one
        for gt in r.gates:
            cx = gt.x + gt.w / 2
            hang = 17 if gt.laundry >= 0 else 0
            for i in range(3):
                dip = gt.wires - hang - i * 6
                pts = [(x, dip - ((x - cx) / 58.0) ** 2 * (dip + 12)) for x in range(int(cx) - 64, int(cx) + 65, 4)]
                pygame.draw.lines(lo, pal.balsam, False, pts, 1)
            if gt.laundry >= 0:
                g.sprite(img(f"vela{gt.laundry}.png"), cx, gt.wires - hang - 1, h=18, anchor="midtop",
                         angle=3 * math.sin(r.t * 3 + gt.x * 0.01))
                for dx in (-7, 7):
                    g.sprite(img("knagis.png"), cx + dx, gt.wires - hang, h=4)

        # chimneys and bridge lamps
        for gt in r.gates:
            x, top = int(gt.x), int(gt.top)
            if gt.kind == "lukturis":
                pygame.draw.rect(lo, pal.balsam, (x + 4, top + 6, 3, int(ROOF_Y) - top - 6))
                pygame.draw.rect(lo, pal.balsam, (x, top, 11, 8))
                pygame.draw.rect(lo, pal.amber, (x + 2, top + 2, 7, 5))
            else:
                pygame.draw.rect(lo, pal.concrete, (x, top, int(gt.w), int(ROOF_Y) - top))
                pygame.draw.rect(lo, pal.dark(pal.concrete), (x + int(gt.w) - 5, top, 5, int(ROOF_Y) - top))
                pygame.draw.rect(lo, pal.balsam, (x - 2, top, int(gt.w) + 4, 4))
            cx = gt.x + gt.w / 2
            if gt.cat:
                near = abs(cx - PIGEON_X) < 46
                g.sprite(img("kakis_kepa.png" if near else "kakis.png"), cx, gt.top + 1, h=15, anchor="midbottom")
            if gt.sweep:
                g.sprite(img("slaukis.png"), cx, gt.top + 1, h=22, anchor="midbottom")

        for c in r.carpets:
            frame = 1 + int(r.t * 5) % 2
            g.sprite(img(f"vecmamina{frame}.png"), c.x, c.y - 2, h=28)
            if c.done and c.t < 0.9:
                g.sprite(img("putekli.png"), c.x - 30 * c.t, c.y + 8, h=20 + 24 * c.t,
                         alpha=int(255 * (1 - c.t / 0.9)))

        for s in r.seed_items:
            g.sprite(img("seklina.png"), s.x, s.y + 1.5 * math.sin(r.t * 5 + s.x * 0.1), h=7)
        for gl in r.gulls:
            g.sprite(img("kaija1.png" if int(r.t * 8) % 2 else "kaija2.png"), gl.x, gl.y, h=13)
            if gl.x > W:      # warning mark at the screen edge
                g.text("!", W - 8, int(gl.y) - 6, pal.carmine, shadow=pal.plaster)
        for p in r.presents:
            g.sprite(img("davana.png"), p.x, p.y, h=5)

        streak = pal.lite(pal.plaster, 0.5)
        for wx, wy, ln, age in self.wind:
            if int(age * 30) % 3 != 2:
                pygame.draw.line(lo, streak, (int(wx), int(wy)), (int(wx + ln), int(wy)))

        self._pigeon(g)

        self._hud(g)
        self._crowd_hint(g, r.cheer_ready, r.t)

    # far skyline, sky and clouds
    def _backdrop(self, g):
        r, pal, lo = self.r, g.pal, g.lo
        if self.sky is None:
            self._ease_sky(1.0)
        sky = tuple(round(c) for c in self.sky)
        lo.fill(sky)
        pygame.draw.rect(lo, pal.lite(sky, 0.18), (0, 96, W, 30))
        pygame.draw.rect(lo, pal.lite(sky, 0.36), (0, 126, W, 54))
        # far clouds cut out of a photographed sky, drifting slower than the drawn near ones
        clouds = self.ctx.image("makoni.png")
        clouds.set_alpha(96)                     # thin: they take the sky's colour and never hide the play
        cw = clouds.get_width()
        off = -int(r.dist * 0.03 + r.t * 1.5) % cw
        lo.blit(clouds, (off - cw, 2))
        lo.blit(clouds, (off, 2))
        off = r.dist * 0.08
        for i in range(int(off // 90) - 1, int(off // 90) + 5):          # clouds
            hh = _h(i)
            x, y = i * 90 - off + hh % 40, 14 + hh % 46
            pygame.draw.rect(lo, pal.plaster, (x, y, 30, 5))
            pygame.draw.rect(lo, pal.plaster, (x + 8, y - 4, 14, 4))
        far = pal.dark(sky, 0.3)
        smoke = pal.lite(sky, 0.45)
        wind = 0.7 + 0.3 * math.sin(r.t * 0.23)                          # a gusty day: smoke leans and lifts
        off = r.dist * 0.3
        for i in range(int(off // 26) - 1, int(off // 26) + 14):         # distant houses
            hh = _h(i + 1000)
            x = int(i * 26 - off)
            z = r.zone_at(r.dist + max(0, x))
            if z == "tilts":
                pygame.draw.rect(lo, far, (x, 136 + hh % 5, 26, 44))
                continue
            top = 132 - hh % (34 if z == "vecriga" else 16)
            pygame.draw.rect(lo, far, (x, top, 26, H - top))
            roof = top
            if z == "vecriga" and hh % 5 == 0:                           # a spire
                pygame.draw.polygon(lo, far, [(x + 8, top), (x + 13, top - 34), (x + 18, top)])
            elif hh % 2:                                                 # pitched roof
                pygame.draw.polygon(lo, far, [(x, top), (x + 13, top - 8), (x + 26, top)])
                roof = top - 4
            if hh % 3 == 0:
                pygame.draw.rect(lo, pal.amber, (x + 6 + hh % 12, top + 6, 3, 3))
            if hh % 7 == 2:                                              # a TV aerial on the ridge
                ax = x + 13
                pygame.draw.line(lo, far, (ax, roof), (ax, roof - 9))
                for k, ww in ((2, 4), (5, 3), (8, 2)):
                    pygame.draw.line(lo, far, (ax - ww, roof - k), (ax + ww, roof - k))
            elif hh % 4 == 1:                                            # a chimney that is lit
                cx = x + 4 + hh % 14
                pygame.draw.rect(lo, far, (cx, roof - 5, 3, 6))
                for k in range(4):                                       # its smoke, puff by puff
                    a = (r.t * 0.4 + k / 4 + (hh % 97) / 97) % 1.0
                    sx = cx + 1 - a * 14 * wind + math.sin(a * 5 + hh) * 1.5
                    sy = roof - 6 - a * 11 * (1.2 - wind * 0.5)
                    sz = 1 + int(a * 2.6)
                    if a < 0.8 or k % 2:
                        lo.fill(smoke, (int(sx - sz / 2), int(sy - sz / 2), sz, sz))

    # rooftops, courtyards and the bridge
    def _ground(self, g):
        r, pal, lo = self.r, g.pal, g.lo
        ry = int(ROOF_Y)
        seg = 8
        start = -int(r.dist % seg)
        for x in range(start, W, seg):
            if r.zone_at(r.dist + x) == "tilts":
                pygame.draw.rect(lo, pal.daugava, (x, ry + 8, seg, H - ry - 8))
                if ((r.dist + x) // seg) % 3 == 0:
                    pygame.draw.rect(lo, pal.lite(pal.daugava, 0.3), (x, ry + 16 + (x * 7) % 9, 5, 1))
                pygame.draw.rect(lo, pal.concrete, (x, ry, seg, 8))
                pygame.draw.rect(lo, pal.plaster, (x, ry, seg, 1))
                pygame.draw.rect(lo, pal.dark(pal.concrete), (x, ry + 6, seg, 2))
                if ((r.dist + x) // seg) % 10 == 0:                      # bridge pier
                    pygame.draw.rect(lo, pal.dark(pal.concrete), (x, ry + 8, seg, H - ry - 8))
            else:
                pygame.draw.rect(lo, pal.brick, (x, ry, seg, H - ry))
                for y in range(ry + 5, H, 6):
                    pygame.draw.rect(lo, pal.carmine, (x, y, seg, 1))
                pygame.draw.rect(lo, pal.plaster, (x, ry, seg, 1))
        for yd in r.yards:                                               # courtyards cut into the roofs
            x0, w = int(yd.x0), int(yd.x1 - yd.x0)
            pygame.draw.rect(lo, pal.dark(pal.daugava, 0.3), (x0, ry, w, H - ry))
            pygame.draw.rect(lo, pal.plaster, (x0 - 1, ry, 2, H - ry))
            pygame.draw.rect(lo, pal.plaster, (x0 + w - 1, ry, 2, H - ry))
            pygame.draw.rect(lo, pal.concrete, (x0 + 1, int(YARD_Y), w - 2, H - int(YARD_Y)))
        for c in r.cars_on_street:
            g.sprite(self.ctx.image("zigulis_netirs.png" if c.hit else "zigulis.png"), c.x, YARD_Y + 2,
                     h=16, anchor="midbottom")

    def _pigeon(self, g):
        r, img = self.r, self.ctx.image
        x, y = PIGEON_X, r.y
        size = 20 * (1 + 0.04 * r.fat)
        if r.state != "play":
            t = r.crash_t
            g.sprite(img("balodis_apdullis.png"), x, y, h=size, angle=-20 * min(1.0, t * 3))
            for i in range(3):                                           # stars round the head
                a = t * 6 + i * 2.1
                g.sprite(img("zvaigzne.png"), x + 6 + 9 * math.cos(a), y - 10 + 3 * math.sin(a), h=5)
            for i in range(7):                                           # feathers
                a = i * 0.9 + 0.4
                g.sprite(img("spalva.png"), x + math.cos(a) * 40 * min(t, 1.2), y + math.sin(a) * 24 * min(t, 1.2) + 14 * t * t,
                         h=4, angle=t * 200 + i * 50, alpha=max(0, int(255 * (1 - t / 2.0))))
            by = min(H + 10, y + 60 * t + 160 * t * t)                   # the bread goes to the crowd below
            g.sprite(img("maize.png"), x + 12 + 10 * t, by, h=4, angle=t * 300)
            return
        if r.safe > 0 and int(r.t * 14) % 2:
            return                                                       # blink while the luck lasts
        if r.gliding:
            name = "balodis_plane.png"
        elif r.flap_t < 0.14:
            name = "balodis_leja.png"
        elif r.flap_t < 0.34 or r.vy > 60:
            name = "balodis_augsa.png"
        elif not r.started:
            name = "balodis_augsa.png" if int(r.t * 5) % 2 else "balodis_leja.png"
        else:
            name = "balodis_plane.png"
        ang = max(-28.0, min(22.0, -r.vy * 0.13))
        g.sprite(img(name), x, y, h=size, angle=ang)
        if r.ushanka:
            g.sprite(img("cepure.png"), x, y, h=size, angle=ang)
        k = size / 28.0                                                  # bread in the beak
        ox, oy = 16.5 * k, -4.6 * k
        a = math.radians(-ang)
        g.sprite(img("maize.png"), x + ox * math.cos(a) - oy * math.sin(a), y + ox * math.sin(a) + oy * math.cos(a),
                 h=4 * k / 0.714, angle=ang)

    def _hud(self, g):
        r, pal, ctx = self.r, g.pal, self.ctx
        g.text(ctx.t("hud.score", n=r.score), 4, 3, pal.plaster, shadow=pal.balsam,
               scale=ctx.fx.bump_scale("score"))
        rec = ctx.record
        if rec:
            g.text(ctx.t("hud.record", n=max(rec, r.score)), W - 4, 3, pal.amber, align="right", shadow=pal.balsam)
        # weight: every seed is a notch
        g.text(ctx.t("hud.weight"), 4, 16, pal.plaster, shadow=pal.balsam)
        bx = 6 + g.text_width(ctx.t("hud.weight"))
        for i in range(core.FAT_MAX):
            col = (pal.amber if i < 6 else pal.carmine) if i < r.fat else pal.dark(pal.daugava)
            pygame.draw.rect(g.lo, pal.balsam, (bx + i * 5, 18, 5, 8))
            pygame.draw.rect(g.lo, col, (bx + i * 5 + 1, 19, 3, 6))
        if r.luck:
            g.sprite(ctx.image("laime.png"), bx + core.FAT_MAX * 5 + 8, 22, h=9)

        if not r.started:
            if int(r.t * 2.5) % 2 == 0:
                g.text(ctx.t("start.flap"), W // 2, 120, pal.amber, scale=2, align="center", shadow=pal.balsam)
            g.text(ctx.t("start.glide"), W // 2, 148, pal.plaster, align="center", shadow=pal.balsam)
        if r.state != "play":
            why = r.crash_by or "jumts"
            if why == "jumts" and r.zone == "tilts":
                why = "tilts"
            pygame.draw.rect(g.lo, pal.balsam, (0, 88, W, 32))
            pygame.draw.rect(g.lo, pal.amber, (0, 88, W, 1))
            pygame.draw.rect(g.lo, pal.amber, (0, 119, W, 1))
            g.text(ctx.t("crash.bang"), W // 2, 46, pal.amber, scale=3, align="center", shadow=pal.balsam, layer="hd")
            g.text(ctx.t("crash." + why), W // 2, 92, pal.plaster, align="center", layer="hd")
            if r.crash_t > 0.9:
                g.text(ctx.t("crash.bread"), W // 2, 105, pal.amber, align="center", layer="hd")
