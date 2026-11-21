"""Jumta balodis: the engine plug-in. Rules live in core.py, this file only
turns engine input into rule input and draws the state."""
import math
import random

import pygame

from rbg import juice
from rbg import Game, Result
from rbg.juice import clamp01, ease_out_back, punch, squash

from . import core
from .core import PIGEON_X, PX_PER_M, ROOF_Y, YARD_Y, ZONE_M, W, H

HOME_SHOW = 3.2       # seconds the homecoming band stays up (within the rules' HOME_TIME)
HOME_Y = 48           # its middle: high in the sky, clear of the HUD
ROOMY = 14.0          # extra pixels of gap in a gate for a beginner, none for a regular
SOUNDS = {            # rule event -> (engine sound, volume); the rest get juice in _react
    "kaija": ("blip", 0.5),
    "publika": ("coin", 0.8),
    "zagle": ("hurt", 0.6),
}
RANKS = ((core.GOAL_M, "rank.gailis"), (300, "rank.jumtu"), (100, "rank.pagalma"), (0, "rank.zvirbulis"))


def _h(n: int) -> int:
    """Small stable hash, so the far skyline is the same every frame."""
    n = (n * 2654435761) & 0xFFFFFFFF
    return (n ^ (n >> 15)) & 0xFFFF


def tiled(lo, img, x0, x1, y, scroll):
    """Blit a sideways-repeating strip over screen columns x0..x1, scrolled by `scroll`."""
    x0, x1 = max(0, int(x0)), min(W, int(x1))
    if x1 <= x0:
        return
    tw = img.get_width()
    lo.set_clip(pygame.Rect(x0, 0, x1 - x0, H))
    x = x0 - (int(scroll) + x0) % tw
    while x < x1:
        lo.blit(img, (x, y))
        x += tw
    lo.set_clip(None)


def stretched(g, cache, img, x, y, h, angle=0.0, sx=1.0, sy=1.0, anchor="center"):
    """g.sprite with a squash or stretch (sx along the body, sy across it) laid on
    before the turn, so the pigeon squashes and stretches along its own body."""
    if abs(sx - 1) < 0.015 and abs(sy - 1) < 0.015:
        return g.sprite(img, x, y, h=h, angle=angle, anchor=anchor)
    h_px = max(1, round(h * g.scale))
    w_px = max(1, round(img.get_width() * h_px / img.get_height()))
    size = (max(1, round(w_px * sx)), max(1, round(h_px * sy)))
    key = (id(img), size)
    hit = cache.get(key)
    if hit is None or hit[0] is not img:
        if len(cache) > 300:
            cache.clear()
        hit = cache[key] = (img, pygame.transform.scale(img, size))
    s = pygame.transform.rotate(hit[1], angle) if angle else hit[1]
    r = s.get_rect()
    p = (round(x * g.scale), round(y * g.scale))
    if anchor == "midbottom":
        r.midbottom = p
    else:
        r.center = p
    g.hd.blit(s, r)
    return r


class Cast:
    """Small lives for the people and the cat on the roofs: blinks, breath, a
    fidget now and then, and a quick answer to what the pigeon does. All of it
    is drawing only, from its own random stream, so seeded rounds stay the same."""

    def __init__(self, seed):
        self.rng = random.Random(f"balodis-cast-{seed}")
        self.who = {}                     # id(thing) -> its little state

    def of(self, thing):
        st = self.who.get(id(thing))
        if st is None or st["obj"] is not thing:
            k = self.rng
            st = self.who[id(thing)] = dict(obj=thing, ph=k.uniform(0, 6.3), blink=0.0,
                                            next_blink=k.uniform(0.5, 3.0), fidget=0.0,
                                            next_fidget=k.uniform(1.5, 4.0), react=0.0, mood=None)
        return st

    def update(self, dt, alive):
        k = self.rng
        keep = {id(a) for a in alive}
        self.who = {i: st for i, st in self.who.items() if i in keep}
        for st in self.who.values():
            st["blink"] = max(0.0, st["blink"] - dt)
            st["next_blink"] -= dt
            if st["next_blink"] <= 0:
                st["blink"] = 0.13
                st["next_blink"] = k.uniform(1.8, 4.5)
            st["fidget"] = max(0.0, st["fidget"] - dt)
            st["next_fidget"] -= dt
            if st["next_fidget"] <= 0:
                st["fidget"] = 0.5
                st["next_fidget"] = k.uniform(2.5, 6.0)
            st["react"] = max(0.0, st["react"] - dt)


class JumtaBalodis(Game):
    def start(self, ctx):
        self.ctx = ctx
        self.r = core.Balodis(seed=ctx.seed or 0)
        self.wind = []                # glide streaks: [x, y, length, age]
        self.wind_t = 0.0
        self.sparkle_t = 0.0
        self.landed = False
        self.sky = None               # the sky's colour, easing from one district's to the next
        self.cast = Cast(ctx.seed or 0)
        self.fit = {}                 # squashed pigeon frames
        self.flap_s, self.flap_age = 0.0, 9.0     # last flap's strength and how long ago
        self.gone_seeds = []          # seeds just eaten, shrinking into the beak: [x, y, age]
        self.car_hit = {}             # id(car) -> seconds since it was hit
        self.home_over = False        # the rooster's homecoming band has gone and the flight goes on

    # ------------------------------------------------------------------ rules
    def update(self, dt, inp):
        r = self.r
        ev = inp.fired("VICINI")
        flap = ev.strength if ev else None
        was_started = r.started
        presents = {id(p): p for p in r.presents}
        seeds = {id(s): s for s in r.seed_items}
        sweeps = {id(gt): gt.sweep_done for gt in r.gates if gt.sweep}
        carpets = {id(c): c.done for c in r.carpets}
        cars = {id(c): c.hit for c in r.cars_on_street}
        crowd = getattr(inp, "crowd", None)          # people behind the player can send a gift
        self.watchers = crowd.count if crowd else 0
        if crowd and (crowd.cheered or crowd.jumps):
            r.cheer()
        r.update(dt,
                 flap=flap,
                 glide=inp.level("PLANE"),
                 squat=inp.down("TUPIES"))
        self._react(dt, flap, was_started, presents)
        self._animate(dt, flap, seeds, sweeps, carpets, cars)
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
            ctx.sound("coo", 0.5)                    # the pigeon is pleased with the new district
            if "majas" not in r.events:              # at the rooster the homecoming has the screen;
                self._zone_banner()                  # the district is named when it is over
        if r.won and not self.home_over and r.home_t >= HOME_SHOW:
            self.home_over = True
            if r.state == "play":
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
            if r.crash_by == "kakis":
                ctx.sound("meow", 0.7, pitch=-3)     # the cat got it
        if "vadi" in r.events:                       # into the wires: thrown back down, a couple of seeds lost
            ctx.sound("thud", 0.5)
            ctx.sound("miss", 0.4)
            ctx.sound("static", 0.5)                 # a crackle off the line
            fx.break_combo()
            fx.shake(0.12)
            fx.hitstop(0.04)
            fx.sparks(x + 4, y - 8, pal.amber, 10, 110)
            fx.flash(pal.plaster, 0.06, 60)
            fx.burst(x, y - 6, pal.plaster, n=6, speed=50, life=0.6, size=1, gravity=120, fade_to=pal.concrete)
        if "majas" in r.events:                      # the rooster: bread delivered
            ctx.sound("fanfare")
            ctx.sound("coo", 0.8)
            fx.confetti()
            fx.flash(pal.amber, 0.25, 90)
            fx.ring(x, y, 4, 40, pal.amber, 0.6)
            fx.ring(x, y, 2, 70, pal.plaster, 0.9)
            fx.bump("score")
            self.peal = 0                            # church bells ring us home, one note at a time
        if r.won and r.state == "play" and r.home_t < core.HOME_TIME:
            notes = (0, 4, 7, 12, 7, 12)
            due = int(r.home_t / 0.45)
            if getattr(self, "peal", 99) <= due and self.peal < len(notes):
                ctx.sound("bell", 0.45, pitch=notes[self.peal])
                if self.peal % 2 == 0:
                    fx.sparks(x + 12, y - 10, pal.amber, 6, 60)
                self.peal += 1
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

    def _animate(self, dt, flap, seeds, sweeps, carpets, cars):
        """Character and object animation state: drawing only, never the rules."""
        r = self.r
        self.flap_age += dt
        if "vicini" in r.events:
            self.flap_s, self.flap_age = max(0.0, min(1.0, flap or 0.0)), 0.0
        alive = {id(s) for s in r.seed_items}
        for sid, sd in seeds.items():                    # a seed eaten shrinks into the beak
            if sid not in alive and sd.taken:
                self.gone_seeds.append([sd.x, sd.y, 0.0])
        for gs in self.gone_seeds:
            gs[2] += dt
        self.gone_seeds = [gs for gs in self.gone_seeds if gs[2] < 0.18]
        self.cast.update(dt, [gt for gt in r.gates if gt.cat or gt.sweep] + list(r.carpets))
        for gt in r.gates:
            if gt.sweep and gt.sweep_done and not sweeps.get(id(gt), True) and "laime" in r.events:
                st = self.cast.of(gt)
                st["react"], st["mood"] = 1.2, "sveic"   # he lifts his hat to the lucky pigeon
            if gt.cat:
                st = self.cast.of(gt)
                cx = gt.x + gt.w / 2
                if st["mood"] is None and cx < PIGEON_X - 30 and r.state == "play":
                    st["mood"], st["react"] = "sulk", 99.0   # missed it: turns its back and sulks
                if r.crash_by == "kakis" and "bliks" in r.events and abs(cx - PIGEON_X) < 46:
                    st["mood"], st["react"] = "gloat", 99.0
        for c in r.carpets:
            if c.done and not carpets.get(id(c), True):
                st = self.cast.of(c)
                st["react"], st["mood"] = 1.3, "dusmas"  # granny shakes her fist at the pigeon
        live = {id(c) for c in r.cars_on_street}
        self.car_hit = {i: t + dt for i, t in self.car_hit.items() if i in live}
        for c in r.cars_on_street:
            if c.hit and not cars.get(id(c), True):
                self.car_hit[id(c)] = 0.0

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
        if r.won:                                    # past the rooster: round the districts again
            if r.zone_index % len(core.ZONES) == 0:
                fx.pop(ctx.t("zone.lap", n=r.zone_index // len(core.ZONES) + 1), W // 2, 62, pal.plaster,
                       life=2.5, rise=4)
        elif r.zone_index > 0:
            fx.pop(ctx.t("zone.rooster"), W // 2, 62, pal.plaster, life=2.5, rise=4)

    # ------------------------------------------------------------------- draw
    def draw(self, g):
        r, pal, lo, ctx = self.r, g.pal, g.lo, self.ctx
        img = ctx.image
        self._backdrop(g)

        # the golden rooster: ahead all the way, and at the end of Vecrīga it is there
        rx = 236 + 56 * math.exp(-r.metres / 350.0)
        to_go = core.GOAL_M * core.PX_PER_M - r.dist
        if to_go > -(PIGEON_X + 40):                 # it comes up, is passed, and then there is one ahead again
            rx = min(rx, PIGEON_X + 22 + to_go)
        pygame.draw.polygon(lo, pal.verdigris, [(rx - 7, ROOF_Y), (rx - 4, 96), (rx - 2, 92), (rx, 50),
                                                (rx + 2, 92), (rx + 4, 96), (rx + 7, ROOF_Y)])
        pygame.draw.rect(lo, pal.dark(pal.verdigris), (rx - 5, 96, 10, 3))
        g.sprite(img("gailis.png"), rx, 52, h=20, anchor="midbottom")
        self._home_band(g)                           # behind everything that can hit the pigeon

        # grannies need a wall to lean out of
        for c in r.carpets:
            # a photographed plastered house wall, its tile eave overhanging by 2
            top = int(c.y) - 34
            lo.blit(img("siena.png"), (int(c.x) - 24, top), pygame.Rect(0, 0, 48, int(ROOF_Y) - top))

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
                # photographed brick chimney: the shaft fills x .. x + w, the slab overhangs 2
                lo.blit(img("skurstenis.png"), (x - 2, top), pygame.Rect(0, 0, int(gt.w) + 4, int(ROOF_Y) - top))
            cx = gt.x + gt.w / 2
            if gt.cat:
                self._cat(g, gt, cx)
            if gt.sweep:
                self._sweep(g, gt, cx)

        for c in r.carpets:
            st = self.cast.of(c)
            if st["mood"] == "dusmas" and st["react"] > 0:
                shake = math.sin(st["react"] * 26) * 3       # the fist shakes
                g.sprite(img("vecmamina_dusmas.png"), c.x, c.y - 2, h=28, angle=shake * 0.6)
            else:
                frame = 1 + int(r.t * 5) % 2
                g.sprite(img(f"vecmamina{frame}.png"), c.x, c.y - 2 + 0.5 * math.sin(r.t * 10 + st["ph"]), h=28)
            if c.done and c.t < 0.9:
                g.sprite(img("putekli.png"), c.x - 30 * c.t, c.y + 8, h=20 + 24 * c.t,
                         alpha=int(255 * (1 - c.t / 0.9)))

        for s in r.seed_items:
            g.sprite(img("seklina.png"), s.x, s.y + 1.5 * math.sin(r.t * 5 + s.x * 0.1), h=7)
        for sx_, sy_, age in self.gone_seeds:                # eaten: shrinks into the beak
            f = age / 0.18
            g.sprite(img("seklina.png"), sx_ + (PIGEON_X + 12 - sx_) * f, sy_ + (r.y - 2 - sy_) * f,
                     h=max(1.0, 7 * (1 - f) * punch(f, 0.6)), alpha=int(255 * (1 - f * 0.6)))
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

    def _zone_runs(self):
        """Screen columns of each district on screen: [(x0, x1, zone)], as the
        foreground has them (a district starts every ZONE_M metres)."""
        r, span = self.r, ZONE_M * PX_PER_M
        runs, x = [], 0.0
        while x < W:
            nxt = (math.floor((r.dist + x) / span) + 1) * span - r.dist
            runs.append((x, min(float(W), nxt), r.zone_at(r.dist + x)))
            x = nxt
        return runs

    # far skyline, sky and clouds
    def _backdrop(self, g):
        r, pal, lo = self.r, g.pal, g.lo
        img = self.ctx.image
        if self.sky is None:
            self._ease_sky(1.0)
        sky = tuple(round(c) for c in self.sky)
        lo.fill(sky)
        pygame.draw.rect(lo, pal.lite(sky, 0.18), (0, 96, W, 30))
        pygame.draw.rect(lo, pal.lite(sky, 0.36), (0, 126, W, 54))
        # far clouds cut out of a photographed sky, drifting slower than the near ones
        clouds = img("makoni.png")
        clouds.set_alpha(96)                     # thin: they take the sky's colour and never hide the play
        cw = clouds.get_width()
        off = -int(r.dist * 0.03 + r.t * 1.5) % cw
        lo.blit(clouds, (off - cw, 2))
        lo.blit(clouds, (off, 2))
        off = r.dist * 0.08
        for i in range(int(off // 90) - 1, int(off // 90) + 5):          # near cumulus puffs, photographed
            hh = _h(i)
            puff = img(f"makonis{hh % 3}.png")
            lo.blit(puff, (int(i * 90 - off + hh % 40) - 6, 8 + hh % 46))
        # distant roofs: photographed skylines, wooden houses or the old town's spires;
        # across the river only the far bank, low
        if getattr(self, "_bank", None) is None:
            far = img("tals_agenskalns.png")
            self._bank = pygame.transform.scale(far, (far.get_width(), far.get_height() // 2))
        off = r.dist * 0.3
        for x0, x1, z in self._zone_runs():
            strip = self._bank if z == "tilts" else img(f"tals_{z}.png")
            tiled(lo, strip, x0, x1, 152 - strip.get_height(), off)

    # rooftops, courtyards and the bridge
    def _ground(self, g):
        r, pal, lo = self.r, g.pal, g.lo
        img = self.ctx.image
        ry = int(ROOF_Y)
        seg = 8
        for x0, x1, z in self._zone_runs():
            if z != "tilts":                                             # photographed tile roofs
                tiled(lo, img("jumts.png"), x0, x1, ry, r.dist)
                continue
            tiled(lo, img("upe.png"), x0, x1, ry + 8, r.dist * 0.6)     # the Daugava, slower than the deck
            lo.set_clip(pygame.Rect(int(x0), 0, int(x1) - int(x0), H))
            pygame.draw.rect(lo, pal.concrete, (0, ry, W, 8))
            pygame.draw.rect(lo, pal.plaster, (0, ry, W, 1))
            pygame.draw.rect(lo, pal.dark(pal.concrete), (0, ry + 6, W, 2))
            start = -int(r.dist % seg)
            for x in range(start, W, seg):
                if ((r.dist + x) // seg) % 10 == 0:                      # bridge pier
                    pygame.draw.rect(lo, pal.dark(pal.concrete), (x, ry + 8, seg, H - ry - 8))
            lo.set_clip(None)
        for yd in r.yards:                                               # courtyards cut into the roofs
            x0, w = int(yd.x0), int(yd.x1 - yd.x0)
            lo.blit(img("pagalms.png"), (x0, ry), pygame.Rect(int(yd.x1) % max(1, 97 - w), 0, w, H - ry))
            pygame.draw.rect(lo, pal.plaster, (x0 - 1, ry, 2, H - ry))
            pygame.draw.rect(lo, pal.plaster, (x0 + w - 1, ry, 2, H - ry))
            pygame.draw.rect(lo, pal.concrete, (x0 + 1, int(YARD_Y), w - 2, H - int(YARD_Y)))
        for c in r.cars_on_street:
            t = self.car_hit.get(id(c), 9.0)
            img = self.ctx.image("zigulis_netirs.png" if c.hit else "zigulis.png")
            if t < 0.45:                                     # splat: the car squats on its springs
                sx, sy = squash(t / 0.45, 0.18)
                stretched(g, self.fit, img, c.x, YARD_Y + 2, 16, sx=sx, sy=sy, anchor="midbottom")
            else:
                g.sprite(img, c.x, YARD_Y + 2, h=16, anchor="midbottom")

    def _pigeon(self, g):
        r, img = self.r, self.ctx.image
        x, y = PIGEON_X, r.y
        size = 30 * (1 + 0.04 * r.fat)            # the photo bird sits small in its canvas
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
        sx = sy = 1.0
        if self.flap_age < 0.4 and self.flap_s > 0.35:      # a strong flap squashes the body...
            q, p = squash(self.flap_age / 0.4, 0.22 * self.flap_s)
            sx, sy = p, q                                    # ...short and tall, then springs back
        elif r.started and r.vy > 70:                        # a dive stretches it long and thin
            k = min(0.16, (r.vy - 70) / 900)
            sx, sy = 1 + k, 1 - k * 0.7
        elif not r.started:                                  # hovering at the start: breathing
            b = math.sin(r.t * 4.0)
            sx, sy = 1 - 0.03 * b, 1 + 0.03 * b
        stretched(g, self.fit, img(name), x, y, size, ang, sx, sy)
        if r.ushanka:
            stretched(g, self.fit, img("cepure.png"), x, y, size, ang, sx, sy)
        k = size / 28.0                                                  # bread in the beak
        ox, oy = 15.5 * k, -1.8 * k       # the photographed birds are pinned with the beak at (121, 48) of 128x112
        a = math.radians(-ang)
        g.sprite(img("maize.png"), x + ox * math.cos(a) - oy * math.sin(a), y + ox * math.sin(a) + oy * math.cos(a),
                 h=3 * k / 0.714, angle=ang)

    def _cat(self, g, gt, cx):
        """The cat breathes and blinks, swipes as the pigeon comes close, sulks when it
        got away and puffs up proudly when it was the cat that stopped it."""
        r, img = self.r, self.ctx.image
        st = self.cast.of(gt)
        near = abs(cx - PIGEON_X) < 46 and r.state == "play"
        breath = 1 + 0.03 * math.sin(r.t * 2.6 + st["ph"])
        y = gt.top + 1
        if st["mood"] == "gloat":
            hop = abs(math.sin(r.t * 7)) * 2
            g.sprite(img("kakis_mirkt.png"), cx, y - hop, h=15 * breath, anchor="midbottom")
        elif st["mood"] == "sulk":                           # back turned, hunched, tail flicking
            g.sprite(img("kakis.png"), cx, y + 0.5, h=14 * breath, anchor="midbottom", flip=True,
                     angle=-6 + 3 * math.sin(r.t * 5 + st["ph"]))
        elif near:                                           # swipe at the pigeon going past
            swipe = 14 * math.sin(r.t * 16 + st["ph"])
            g.sprite(img("kakis_kepa.png"), cx, y, h=15 * breath, anchor="midbottom", angle=-abs(swipe) * 0.6)
        else:
            name = "kakis_mirkt.png" if st["blink"] > 0 else "kakis.png"
            tilt = 7 * math.sin(st["fidget"] / 0.5 * math.pi) if st["fidget"] > 0 else 0.0   # a head tilt
            g.sprite(img(name), cx, y, h=15 * breath, anchor="midbottom", angle=tilt)

    def _sweep(self, g, gt, cx):
        """The chimney sweep breathes, blinks, shifts his brush, and lifts his hat to luck."""
        r, img = self.r, self.ctx.image
        st = self.cast.of(gt)
        y = gt.top + 1
        if st["mood"] == "sveic" and st["react"] > 0:
            t = 1.2 - st["react"]
            g.sprite(img("slaukis_sveic.png"), cx, y - 2 * abs(math.sin(t * 9)) * (st["react"] / 1.2),
                     h=22 * punch(t / 0.3, 0.12), anchor="midbottom")
            return
        name = "slaukis_mirkt.png" if st["blink"] > 0 else "slaukis.png"
        lean = 4 * math.sin(st["fidget"] / 0.5 * math.pi) if st["fidget"] > 0 else 0.0     # leans on the brush
        g.sprite(img(name), cx, y, h=22 * (1 + 0.02 * math.sin(r.t * 2.2 + st["ph"])), anchor="midbottom",
                 angle=lean)

    def _home_band(self, g):
        """The rooster's welcome: a bunting band swings in high in the sky. The flight goes
        on under it, so it is drawn behind the chimneys, wires, gulls and the pigeon, and
        says so at the end: fly on."""
        r, pal, ctx = self.r, g.pal, self.ctx
        if not (r.won and r.state == "play" and r.home_t < HOME_SHOW):
            return
        k = juice.ease_out_back(min(1.0, r.home_t / 0.5, (HOME_SHOW - r.home_t) / 0.3))   # the band swings in
        half = int(20 * max(0.0, k))
        if half <= 0:
            return
        mid = HOME_Y
        pygame.draw.rect(g.lo, pal.balsam, (0, mid - half, W, half * 2))
        pygame.draw.rect(g.lo, pal.amber, (0, mid - half, W, 1))
        pygame.draw.rect(g.lo, pal.amber, (0, mid + half - 1, W, 1))
        for i in range(0, W, 12):                                       # bunting along the band
            pygame.draw.polygon(g.lo, (pal.carmine, pal.plaster)[(i // 12) % 2],
                                [(i, mid - half), (i + 10, mid - half), (i + 5, mid - half + 5)])
        g.text(ctx.t("home.title"), W // 2, mid - 16, pal.amber, align="center", layer="hd",
               scale=max(0.5, 2 * k), shadow=pal.dark(pal.amber, 0.6))
        if r.home_t > 2.3:                                              # and the flight goes on
            if int(r.home_t * 4) % 2 == 0:
                g.text(ctx.t("home.on"), W // 2, mid + 7, pal.amber, align="center", layer="hd")
        elif r.home_t > 0.9:
            g.text(ctx.t("home.hat" if r.hat_home else "home.bread"), W // 2, mid + 7, pal.plaster,
                   align="center", layer="hd")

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
