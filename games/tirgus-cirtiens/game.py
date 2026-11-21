"""Tirgus cirtiens as an engine plug-in (contract version 1).

The rules live in core.py. This file only passes the player's hands and feet
to the rules and draws what the rules hold.
"""
import math
import random

import pygame
from rbg import Game, Result, font
from rbg.juice import clamp01, ease_out_back, punch

from . import core
from .core import COUNTER_Y, FLOOR_Y, Rules, money

# the colours a good bleeds when it is cut: (inside, skin), palette names
GUTS = dict(
    silke=("plaster", "concrete"), maize=("amber", "brick"), kaposts=("plaster", "verdigris"),
    biete=("carmine", "brick"), gurkis=("plaster", "verdigris"), dilles=("verdigris", "verdigris"),
    arbuzs=("carmine", "verdigris"), kartupelis=("plaster", "amber"), banans=("plaster", "amber"),
)
POP_SCALE = {"amber": 1.2}

# ambient life behind the counter: shoppers, steam, drifting clouds, the scale's needle
SHOPPER_FEET = 120          # below the counter top (116), so only heads and shoulders show
SCALE_X, SCALE_FOOT = 270, 118   # the scale stands on the counter top, hd/svari_foto.png drawn midbottom
SCALE_DIAL = 11             # lo units from its foot up to the dial's centre
STEAM_X = 304               # a soup pot somewhere behind the right end of the counter
COATS = ("carmine", "daugava", "verdigris", "brick", "tram", "concrete")
HATS = ("scarf", "cap", "fur", "bare")


class Life:
    """Things going on in the market that have nothing to do with the round.
    Own random stream, so a seeded round plays exactly the same."""

    def __init__(self, ctx):
        self.ctx = ctx
        self.rng = random.Random(f"tirgus-life-{ctx.seed}")
        self.t = 0.0
        self.shoppers = []
        self.next_shopper = 0.6
        self.steam = []
        self.steam_t = 0.0
        self.needle, self.needle_v = 0.0, 0.0
        self.threw = False
        self._halls = None
        self._puffs = {}
        for _ in range(2):                                  # the market is already open
            self._add_shopper(self.rng.uniform(30, 290))

    def _add_shopper(self, x=None):
        k = self.rng
        d = k.choice((-1, 1))
        self.shoppers.append(dict(
            x=x if x is not None else (-8 if d > 0 else 328), d=d, v=k.uniform(7, 15), ph=k.random(),
            coat=k.choice(COATS), hat=k.choice(HATS), bag=k.random() < 0.6, tall=k.randint(0, 2)))

    def update(self, dt, thrown):
        k = self.rng
        self.t += dt
        self.next_shopper -= dt
        if self.next_shopper <= 0 and len(self.shoppers) < 4:
            self._add_shopper()
            self.next_shopper = k.uniform(2.5, 7.0)
        for p in self.shoppers:
            p["x"] += p["d"] * p["v"] * dt
        self.shoppers = [p for p in self.shoppers if -12 <= p["x"] <= 332]
        self.steam_t -= dt
        if self.steam_t <= 0:
            self.steam_t = k.uniform(0.18, 0.35)
            self.steam.append([STEAM_X + k.uniform(-3, 3), 116.0, 0.0, k.uniform(2.2, 3.2), k.uniform(0, 6.3)])
        for s in self.steam:
            s[2] += dt
            s[1] -= (9 + 4 * s[2]) * dt
            s[0] += math.sin(self.t * 1.3 + s[4]) * 4 * dt - 2.5 * dt
        self.steam = [s for s in self.steam if s[2] < s[3]]
        if thrown and not self.threw:                       # the counter jolts when tante throws
            self.needle_v += k.uniform(5, 9) * k.choice((-1, 1))
        self.threw = thrown
        self.needle_v += (-40 * self.needle - 3.5 * self.needle_v) * dt
        self.needle += self.needle_v * dt

    # ------------------------------------------------------------------ drawing
    def halls(self):
        """The pavilions: a digitized photo layer with the sky left transparent (tools/digitize_market.py)."""
        if self._halls is None:
            self._halls = self.ctx.image("lo/haless.png")
        return self._halls

    def draw_back(self, g):
        lo, pal = g.lo, g.pal
        for y0, y1, f in ((0, 18, 0.40), (18, 36, 0.33), (36, 120, 0.26)):     # an overcast Riga sky
            lo.fill(pal.mix(pal.plaster, pal.tram, f), (0, y0, 320, y1 - y0))
        clouds = self.ctx.image("lo/makoni.png")
        w = clouds.get_width()
        off = -int(self.t * 2.5) % w
        lo.blit(clouds, (off - w, 0))
        lo.blit(clouds, (off, 0))
        lo.blit(self.halls(), (0, 0))
        for p in self.shoppers:
            self._shopper(lo, pal, p)
        for x, y, age, life, _ in self.steam:
            f = age / life
            self._puff(lo, pal, x, y, 2 + int(f * 4), int(110 * (1 - f) * min(1.0, age * 4)))

    def _puff(self, lo, pal, x, y, size, alpha):
        key = (size, alpha // 10)
        surf = self._puffs.get(key)
        if surf is None:
            surf = pygame.Surface((size, size), pygame.SRCALPHA, 32)
            surf.fill((*pal.white, key[1] * 10))
            if size > 2:                                    # knock the corners off
                for c in ((0, 0), (size - 1, 0), (0, size - 1), (size - 1, size - 1)):
                    surf.set_at(c, (0, 0, 0, 0))
            self._puffs[key] = surf
        lo.blit(surf, (int(x - size / 2), int(y - size / 2)))

    def _shopper(self, lo, pal, p):
        """A shopper behind the counter, half hidden by it and faded into the hall."""
        back = pal.dark(pal.concrete, 0.2)
        haze = lambda c: pal.mix(c, back, 0.45)
        x, d = int(p["x"]), p["d"]
        step = int((self.t * p["v"] * 0.35 + p["ph"]) * 2) % 2
        top = SHOPPER_FEET - 20 - p["tall"] + step
        coat, skin, ink = haze(getattr(pal, p["coat"])), haze((226, 184, 156)), haze(pal.balsam)
        lo.fill(coat, (x - 3, top + 6, 7, 14))                              # coat
        lo.fill(pal.dark(coat, 0.2), (x - 3 + (5 if d < 0 else 0), top + 7, 2, 8))   # the arm on our side
        lo.fill(skin, (x - 2, top + 1, 5, 5))                               # face
        lo.fill(ink, (x + (1 if d > 0 else -1), top + 3, 1, 1))             # eye, looking where they go
        hat = p["hat"]
        if hat == "scarf":
            lo.fill(haze(pal.carmine if p["coat"] != "carmine" else pal.amber), (x - 3, top, 7, 3))
            lo.fill(haze(pal.carmine if p["coat"] != "carmine" else pal.amber), (x - 3 - d, top + 2, 2, 3))
        elif hat == "cap":
            lo.fill(ink, (x - 2, top, 5, 2))
            lo.fill(ink, (x + 2 * d, top + 1, 2, 1))
        elif hat == "fur":
            lo.fill(haze(pal.dark(pal.brick, 0.4)), (x - 3, top - 2, 7, 4))
        else:
            lo.fill(haze(pal.dark(pal.concrete, 0.4)), (x - 2, top, 5, 2))
        if p["bag"]:                                                        # a string bag of oranges
            bx = x + 4 * d
            lo.fill(ink, (bx, top + 9, 1, 3))
            lo.fill(haze(pal.amber), (bx - 1, top + 12, 3, 3))

    def draw_needle(self, g):
        """The scale's needle quivers on its pivot, the centre of the photographed dial."""
        hd, pal, s = g.hd, g.pal, g.scale
        a = max(-0.9, min(0.9, self.needle + 0.04 * math.sin(self.t * 23)))
        px, py = SCALE_X * s, (SCALE_FOOT - SCALE_DIAL) * s
        tip = (px + math.sin(a) * 4.2 * s, py - math.cos(a) * 4.2 * s)
        pygame.draw.line(hd, pal.carmine, (px, py), tip, max(1, s // 2 + 1))
        pygame.draw.circle(hd, pal.balsam, (px, py), max(1, s // 2 + 1))


WINDUP = 0.28                    # seconds before a throw that she cocks her arm
TANTE_X, TANTE_Y = 20, 62        # top-left of her 48 x 64 frame; her feet are behind the counter
SLASH_LIFE = 0.2                 # seconds a cut line stays on a good


class Tante:
    """The tante's body language: she breathes, blinks, shifts her weight, winds up
    before a throw, stretches into it, and claps or scolds at what the player does.
    Own random stream, so a seeded round plays exactly the same."""

    def __init__(self, seed):
        self.rng = random.Random(f"tirgus-tante-{seed}")
        self.t = 0.0
        self.blink = 0.0                 # seconds left with her eyes shut
        self.next_blink = self.rng.uniform(1.5, 3.5)
        self.sway, self.sway_to, self.next_sway = 0.0, 0.0, self.rng.uniform(3, 6)
        self.react, self.react_t = None, 0.0     # "clap" or "scold", seconds left
        self.throw_age = 9.0             # seconds since her arm went up
        self.was_up = False

    def cheer(self, secs=0.55):
        if self.react != "scold" or self.react_t < 0.2:
            self.react, self.react_t = "clap", secs

    def scold(self, secs=0.65):
        self.react, self.react_t = "scold", secs

    def update(self, dt, throwing):
        k = self.rng
        self.t += dt
        self.blink = max(0.0, self.blink - dt)
        self.next_blink -= dt
        if self.next_blink <= 0:
            self.blink = 0.12
            self.next_blink = k.uniform(2.0, 5.0) if k.random() < 0.8 else 0.25   # now and then a double blink
        self.next_sway -= dt
        if self.next_sway <= 0:                  # she shifts her weight from foot to foot
            self.sway_to = k.choice((-1.0, 0.0, 1.0))
            self.next_sway = k.uniform(2.5, 6.0)
        self.sway += (self.sway_to - self.sway) * min(1.0, dt * 3)
        self.react_t = max(0.0, self.react_t - dt)
        if self.react_t == 0:
            self.react = None
        if throwing and not self.was_up:
            self.throw_age = 0.0
        self.was_up = throwing
        self.throw_age += dt

    def frame(self, r, clock):
        """Which picture, and how much to squash (sx, sy) it."""
        sx = sy = 1.0
        if self.react and r.throw_t <= 0:
            name = "tante_plauksti" if self.react == "clap" else "tante_bar"
            if self.react == "clap":             # a little hop on each clap
                sy = 1 + 0.03 * abs(math.sin(self.react_t * 18))
            else:                                # the finger wags
                sx = 1 + 0.02 * math.sin(self.react_t * 30)
        elif r.throw_t > 0:
            name = "tante_met"
            sy = punch(self.throw_age / 0.35, 0.16)               # springs up into the throw
            sx = 1 / sy
        elif r.state == "play" and r.next_spawn < WINDUP:
            name = "tante_vezas"                  # the wind-up: she crouches a little
            k = 1 - clamp01(r.next_spawn / WINDUP)
            sx, sy = 1 + 0.05 * k, 1 - 0.06 * k
        elif r.bubble_t > 0 and int(clock * 6) % 2:
            name = "tante_runa"
        elif self.blink > 0:
            name = "tante_mirkt"
        else:
            name = "tante"
        breath = math.sin(self.t * 2.4)
        sy *= 1 + 0.015 * breath
        sx *= 1 - 0.008 * breath
        return name, sx, sy

    def draw(self, g, img, r, clock):
        name, sx, sy = self.frame(r, clock)
        im = img(f"lo/{name}.png")
        w, h = im.get_size()
        sw, sh = max(1, round(w * sx)), max(1, round(h * sy))
        if (sw, sh) != (w, h):
            im = pygame.transform.scale(im, (sw, sh))
        foot_x = TANTE_X + w / 2 + round(self.sway)
        g.lo.blit(im, (round(foot_x - sw / 2), TANTE_Y + h - sh))


def stretched(g, cache, img, x, y, h=None, angle=0.0, sx=1.0, sy=1.0, alpha=255):
    """g.sprite with a squash or stretch (sx, sy) laid on after the turn, so a
    flying good stretches along its mostly up-and-down path whatever its spin."""
    if abs(sx - 1) < 0.02 and abs(sy - 1) < 0.02:
        return g.sprite(img, x, y, h=h, angle=angle, alpha=alpha)
    if h is None:
        h = img.get_height() / 4
    h_px = max(1, round(h * g.scale))
    key = (id(img), h_px)
    fit = cache.get(key)
    if fit is None or fit[0] is not img:
        w_px = max(1, round(img.get_width() * h_px / img.get_height()))
        fit = cache[key] = (img, pygame.transform.scale(img, (w_px, h_px)))
    s = pygame.transform.rotate(fit[1], angle) if angle else fit[1]
    s = pygame.transform.scale(s, (max(1, round(s.get_width() * sx)), max(1, round(s.get_height() * sy))))
    if alpha < 255:
        s.set_alpha(max(0, int(alpha)))
    r = s.get_rect(center=(round(x * g.scale), round(y * g.scale)))
    g.hd.blit(s, r)
    return r


class TirgusCirtiens(Game):
    def start(self, ctx):
        self.ctx = ctx
        self.n = len(ctx.players)        # 2: both work the same counter, one till
        self.rules = Rules(ctx.t, rng=ctx.rng, record=ctx.record, players=self.n)
        self.prev = {}          # last position of each hand
        self.hands = {}         # what to draw as cursors
        self.trails = {}        # hand -> [[x, y, age], ...]: every hand leaves its own streak
        self.clock = 0.0
        self.shown_score = 0
        self.banner_seen = ""
        self.sign_landed = False
        self.intro_ticks = 0
        self.last_tick = None
        self.life = Life(ctx)
        self.tante = Tante(ctx.seed)
        self.fit_cache = {}         # goods fitted to size, for the stretched draw
        self.lives_seen = self.rules.lives
        self.crate_hit = [9.0] * self.rules.k["lives"]   # seconds since each crate emptied
        self.bubble_seen, self.bubble_age = "", 9.0
        self.slashes = []           # [x, y, ux, uy, age]: the bright cut line laid across a good
        self.day_age = 9.0          # seconds since a new market day opened

    # ------------------------------------------------------------------ input
    def update(self, dt, inp):
        r = self.rules
        self.clock += dt
        for hand in list(self.trails):
            for pt in self.trails[hand]:
                pt[2] += dt
            self.trails[hand] = [pt for pt in self.trails[hand] if pt[2] < 0.18]
        for i, pl in enumerate(inp.players[:self.n]):
            for side in ("left", "right"):
                hand = (i, side)
                p = pl.pointer(side)
                if not p.tracked:
                    self.prev.pop(hand, None)
                    self.hands.pop(hand, None)
                    self.trails.pop(hand, None)
                    continue
                was = self.prev.get(hand)
                if was and p.speed >= r.k["cut_speed"]:
                    if r.swing(was[0], was[1], p.x, p.y):    # cut along the hand's real path, tick by tick
                        self.ctx.sound("swish", 0.5)
                r.hand(p.x, p.y, p.speed, dt)
                if p.speed >= r.k["cut_speed"] and r.state == "play":
                    self.trails.setdefault(hand, []).append([p.x, p.y, 0.0])
                else:
                    self.trails.pop(hand, None)              # a streak ends when the hand slows down
                self.prev[hand] = (p.x, p.y)
                self.hands[hand] = (p.x, p.y, p.speed >= r.k["cut_speed"])
            for ev in pl.events:
                if ev.action == "CIRTIENS":
                    self.ctx.sound("swish", 0.3)
        crowd = getattr(inp, "crowd", None)          # people behind the player can send a gift
        self.watchers = crowd.count if crowd else 0
        if crowd and (crowd.cheered or crowd.jumps):
            r.cheer()
        r.update(dt)
        for sl in self.slashes:
            sl[4] += dt
        self.slashes = [sl for sl in self.slashes if sl[4] < SLASH_LIFE]
        self.day_age += dt
        self.life.update(dt, r.throw_t > 0)
        self.tante.update(dt, r.throw_t > 0)
        self.crate_hit = [c + dt for c in self.crate_hit]
        if r.lives < self.lives_seen:                # the crate that just emptied jolts
            for i in range(r.lives, min(self.lives_seen, len(self.crate_hit))):
                self.crate_hit[i] = 0.0
        self.lives_seen = r.lives
        if r.bubble_t > 0 and r.bubble != self.bubble_seen:
            self.bubble_age = 0.0
        self.bubble_seen = r.bubble if r.bubble_t > 0 else ""
        self.bubble_age += dt
        r.sounds.clear()            # every sound now comes from the events below, with its effect
        self.feel()
        if r.state == "done":
            return Result(r.score, detail=r.detail(), title=self.ctx.t(r.rank_key()))
        return None

    def abort(self):
        r = self.rules
        return Result(r.score, detail=dict(r.detail(), left_early=True))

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

    # ------------------------------------------------------------------ game feel
    def feel(self):
        """Turn what the rules noted this tick into sparks, sounds and pops."""
        r, ctx, fx, pal = self.rules, self.ctx, self.ctx.fx, self.ctx.pal
        col = lambda name: getattr(pal, name)
        kinds = [e[0] for e in r.events]
        self._tell_flow(hits=kinds.count("cut"), misses=kinds.count("drop") + kinds.count("bumba"))
        flow = getattr(ctx, "flow", None)
        if flow is not None:                        # a beginner gets 10% more time between throws, a regular 25% less
            r.pace = 1.25 - 0.5 * flow.level
        cuts = 0
        for kind, x, y, info in r.events:
            if kind == "cut":
                inside, skin = (col(c) for c in GUTS.get(info["kind"], ("plaster", "amber")))
                n = fx.combo(window=1.0)
                cuts += 1
                fx.sparks(x, y, pal.white, 8 + min(n, 6) * 2, 130)
                fx.shards(x, y, skin, 5)
                fx.shards(x, y, inside, 4, 70)
                fx.ring(x, y, 3, 14 + min(n, 5) * 3, pal.amber if info["bonus"] else inside)
                self._slash(x, y)
                ctx.combo_sound(n, 0.6)
                if info["low"]:                     # a low chop on a rolling melon
                    fx.dust(x, FLOOR_Y + 8, 10, width=18)
                    ctx.sound("thud", 0.9)
                    ctx.sound("crunch", 0.5)
                    fx.shake(0.12)
                else:
                    ctx.sound("chop", 0.9, pitch=min(n, 6) - 1)
                if info["bonus"]:
                    ctx.sound("coin")
                    fx.burst(x, y, pal.amber, 18, 110)
                if info["streak"] >= 3 or info["bonus"]:
                    self.tante.cheer()
                if info["streak"] >= 3:
                    fx.pop(f"x{info['streak']}", x, y - 22, pal.amber, scale=1.5, life=0.7)
            elif kind == "bumba":
                self.tante.scold()
                fx.break_combo()
                fx.bad(x, y)
                fx.sparks(x, y, pal.amber, 14, 150)
                fx.hitstop(0.09)
                ctx.sound("hurt")
                ctx.sound("thud", 0.8, pitch=-6)
            elif kind == "drop":
                self.tante.scold()
                fx.break_combo()
                fx.burst(x, y - 4, pal.carmine, 10, 45, gravity=200)
                fx.dust(x, y + 4, 6)
                fx.shake(0.25)
                fx.flash(pal.carmine, 0.12, 70)
                ctx.sound("miss")
            elif kind == "clang":
                fx.dust(x, y, 8, width=14)
                fx.sparks(x, y - 2, pal.concrete, 6, 80)
                ctx.sound("thud", 0.6, pitch=-8)
                ctx.sound("bell", 0.25, pitch=-12)
            elif kind == "dish":
                self.tante.cheer(0.9)
                fx.big(x, y, color=pal.amber)
                if info["bonus"] >= 100:             # the big one (silķe kažokā) earns confetti
                    fx.confetti(n=40)
                ctx.sound("power", 0.8)
                ctx.sound("fanfare", 0.7)
            elif kind == "stroke":
                fx.ring(x, y, 2, 12, pal.carmine, 0.4)
                ctx.sound("boing", 0.4, pitch=8)
            elif kind == "whiff":
                fx.dust(x, y, 5, width=10)
                ctx.sound("whoosh", 0.4)
            elif kind == "throw":
                ctx.sound("blip", 0.5)
            elif kind == "banana":
                fx.ring(x, y, 4, 22, pal.amber, 0.5, 2)
                ctx.sound("chime", 0.6)
            elif kind == "go":
                ctx.sound("go")
            elif kind == "day":                      # the shutters go up on a new market day
                self.day_age = 0.0
                self.tante.cheer(1.2)
                fx.flash(pal.amber, 0.3, 80)
                fx.confetti(n=36, colors=(pal.amber, pal.plaster, pal.verdigris, pal.carmine))
                fx.ring(160, 32, 6, 70, pal.amber, 0.55, 2)
                fx.shake(0.15)
                ctx.sound("bell", 0.8)
                ctx.sound("chime", 0.6, pitch=5)
                if hasattr(ctx, "music"):
                    ctx.music()                      # the sale's hurry is over: the day starts at its own pace
            elif kind == "sale":                     # closing sale: the market goes wild
                fx.confetti(n=30)
                fx.shake(0.2)
                ctx.sound("fanfare")
                if hasattr(ctx, "music"):
                    ctx.music(hurry=True)
            elif kind == "finish":                   # only the crates end a round now
                fx.shake(0.5)
                fx.flash(pal.carmine, 0.3, 120)
                ctx.sound("lose")
        r.events.clear()
        if cuts > 1:                                 # two or more in one stroke: a real hit
            fx.hitstop(0.05)
            fx.shake(0.15)
        elif cuts:
            fx.hitstop(0.025)
        # the rules' words become pops that punch in
        for p in r.popups:
            fx.pop(p.text, p.x, p.y, col(p.color), scale=p.scale * POP_SCALE.get(p.color, 1.0), life=p.life)
        r.popups.clear()
        if r.score != self.shown_score:
            self.shown_score = r.score
            fx.bump("score")
        if r.banner_t > 0 and r.banner != self.banner_seen:
            fx.bump("banner")
        self.banner_seen = r.banner if r.banner_t > 0 else ""
        # the intro lines tick in, the last ten seconds tick down
        if r.state == "intro":
            due = sum(1 for i in range(3) if r.state_t > 0.3 + i * 0.5)
            if due > self.intro_ticks:
                self.intro_ticks = due
                ctx.sound("tick" if due < 3 else "count", 0.7)
        elif r.state == "play" and r.time_left < 10:
            sec = math.ceil(r.time_left)
            if sec != self.last_tick:
                self.last_tick = sec
                ctx.sound("tick", 0.8, pitch=10 - sec)
        elif r.state in ("end", "done") and not self.sign_landed and r.state_t >= 0.35:
            self.sign_landed = True                  # the board hits the bottom of its chains
            fx.shake(0.35)
            fx.dust(80, 102, 8, width=20)
            fx.dust(240, 102, 8, width=20)
            ctx.sound("thud")

    # ------------------------------------------------------------------ drawing
    def draw(self, g):
        r, ctx, pal = self.rules, self.ctx, g.pal
        img = ctx.image

        # ---- 8-bit world
        lo = g.lo
        self.life.draw_back(g)
        self.tante.draw(g, img, r, self.clock)
        if r.bubble_t > 0:
            self.draw_bubble(g)
        for i in range(r.k["lives"]):
            crate = img("lo/kaste.png" if i < r.lives else "lo/kaste_tuksa.png")
            age = self.crate_hit[i] if i < len(self.crate_hit) else 9.0
            if age < 0.4:                            # an emptied crate jumps and settles
                k = punch(age / 0.4, 0.6)
                cw, ch = crate.get_size()
                big = pygame.transform.scale(crate, (round(cw * k), round(ch * k)))
                lo.blit(big, (4 + i * 16 + cw // 2 - big.get_width() // 2, 4 + ch // 2 - big.get_height() // 2))
            else:
                lo.blit(crate, (4 + i * 16, 4))
        tcol = pal.carmine if r.time_left < 10 and int(self.clock * 4) % 2 else pal.balsam
        g.text(ctx.t("hud.time", s=math.ceil(r.time_left)), 160, 4, tcol, align="center")
        if r.record:
            g.text(ctx.t("hud.record", sum=money(r.record)), 316, 4, pal.daugava, align="right")
        if r.sale and r.state == "play" and int(self.clock * 5) % 2:
            g.text(ctx.t("hud.double"), 160, 16, pal.carmine, scale=2, align="center")
        if r.order and r.state == "play":
            self.draw_order(g)

        # ---- the scale on the counter top, goods in the air, then the counter in front of them
        g.sprite(img("hd/svari_foto.png"), SCALE_X, SCALE_FOOT, anchor="midbottom")
        self.life.draw_needle(g)
        for it in r.items:
            if not it.low:
                wig = math.sin(self.clock * 30) * 8 if it.purr > 0 else 0
                # fast goods stretch along their path (mostly up and down), slow ones at the top are round
                k = 0.0 if it.purr > 0 else min(0.16, abs(it.vy) / 1300)
                stretched(g, self.fit_cache, img(f"hd/{it.kind}.png"), it.x, it.y, angle=it.rot + wig,
                          sx=1 - k * 0.6, sy=1 + k)
        g.sprite(img("hd/lete_foto_hd.png"), 160, 90)
        g.text(ctx.t("hud.sum", sum=money(r.score)), 272, 133, pal.balsam, align="center", layer="hd",
               scale=ctx.fx.bump_scale("score", 1.0, 0.5))
        for i, name in enumerate(r.dishes):
            newest = i == len(r.dishes) - 1
            h = 26 * (1 + 0.5 * r.dish_pop / 0.4) if newest else 26
            g.sprite(img(f"hd/{name}.png"), 92 + i * 32, COUNTER_Y + 2, h=h, anchor="midbottom")
        for it in r.items:
            if it.low:
                sx = sy = 1.0
                if it.kind == "kartupelis":          # a hopping potato squashes where it lands
                    hop = abs(math.sin(it.age * 7 + it.hop))
                    if hop < 0.2:
                        sq = (0.2 - hop) / 0.2 * 0.18
                        sx, sy = 1 + sq, 1 - sq
                    else:
                        sy = 1 + 0.06 * hop
                stretched(g, self.fit_cache, img(f"hd/{it.kind}.png"), it.x, it.y,
                          h=34 if it.kind == "arbuzs" else 26, angle=it.rot, sx=sx, sy=sy)
        for p in r.pieces:
            a = int(255 * max(0.0, min(1.0, p.life / 0.3)))
            age = p.life0 - p.life
            if p.image == "zvaigzne":                # the cut's star snaps open, then fades
                k = 0.4 + 0.6 * ease_out_back(age / 0.08)
            elif p.image == "sirds":                 # hearts swell in
                k = ease_out_back(age / 0.18)
            else:                                    # halves burst apart a touch bigger, then tumble
                k = punch(age / 0.22, 0.25)
            base = p.h if p.h is not None else img(f"hd/{p.image}.png").get_height() / 4
            g.sprite(img(f"hd/{p.image}.png"), p.x, p.y, h=max(1.0, base * k), angle=p.rot, alpha=a)

        # ---- the hands
        s = g.scale
        for trail in self.trails.values():                    # one streak per hand, never hand to hand
            self.draw_trail(g, trail)
        self.draw_slashes(g)
        for (i, side), (x, y, fast) in self.hands.items():
            g.sprite(img("hd/cimds.png"), x, y, h=20 if fast else 24, flip=(side == "left"))
            if self.n == 2:                              # a cuff in the player's colour
                pygame.draw.rect(g.hd, pal.lite(pal.tram) if i else pal.amber,
                                 pygame.Rect((x - 5) * s, (y + 10) * s, 10 * s, 3 * s))

        # ---- words on top (popups, shake and the red flash are ctx.fx's now: see feel())
        if r.banner_t > 0:
            g.text(r.banner, 160, 22, pal.amber, scale=ctx.fx.bump_scale("banner", 2.0, 0.4, 0.3),
                   align="center", shadow=pal.balsam, layer="hd")
        if self.day_age < 2.2 and r.state == "play":         # which day it is, under JAUNA DIENA!
            k = ease_out_back(self.day_age / 0.3)
            g.text(ctx.t("day_n", n=r.day), 160, 41, pal.plaster, scale=max(0.5, k),
                   align="center", shadow=pal.balsam, layer="hd")
        if r.state == "intro":
            for i, key in enumerate(("intro.line1", "intro.line2", "intro.line3")):
                if r.state_t > 0.3 + i * 0.5:
                    g.text(ctx.t(key), 160, 84 + i * 14, pal.carmine if i == 2 else pal.daugava,
                           align="center", shadow=pal.plaster, layer="hd")
        self._crowd_hint(g, r.cheer_ready, self.clock)
        if r.state in ("end", "done"):
            self.draw_sign(g)

    def _slash(self, x, y):
        """Lay a bright cut line across the good, along the nearest hand's streak."""
        best, ux, uy = 1e9, 0.7071, -0.7071
        for trail in self.trails.values():
            if len(trail) >= 2:
                (x0, y0, _), (x1, y1, _) = trail[max(0, len(trail) - 4)], trail[-1]
                d = (x1 - x) ** 2 + (y1 - y) ** 2
                ln = math.hypot(x1 - x0, y1 - y0)
                if d < best and ln > 0.5:
                    best, ux, uy = d, (x1 - x0) / ln, (y1 - y0) / ln
        self.slashes.append([x, y, ux, uy, 0.0])
        del self.slashes[:-6]

    def draw_slashes(self, g):
        """Each cut flashes a thin white line through the good: it shoots out to full
        length in a few frames, then thins away. Sharp, not soft."""
        pal, s = g.pal, g.scale
        for x, y, ux, uy, age in self.slashes:
            grow = clamp01(age / 0.05)
            half = 22 * (0.4 + 0.6 * grow)
            fade = 1 - clamp01((age - 0.05) / (SLASH_LIFE - 0.05))
            w = max(1, round(3 * s * fade))
            a = ((x - ux * half) * s, (y - uy * half) * s)
            b = ((x + ux * half) * s, (y + uy * half) * s)
            pygame.draw.line(g.hd, pal.amber, a, b, w + 2 * (s // 2 or 1))
            pygame.draw.line(g.hd, pal.white, a, b, w)

    def draw_trail(self, g, trail):
        """A hand's streak: thin and amber at the tail, thick and white-hot at the hand,
        with a dark edge so it reads against the pale sky and the plaster banner."""
        n = len(trail)
        if n < 2:
            return
        pal, s, hd = g.pal, g.scale, g.hd
        pts = [(x * s, y * s) for x, y, _ in trail]
        normals = []
        for i in range(n):                                   # the side direction at each point
            (ax, ay), (bx, by) = pts[max(0, i - 1)], pts[min(n - 1, i + 1)]
            ln = math.hypot(bx - ax, by - ay) or 1.0
            normals.append((-(by - ay) / ln, (bx - ax) / ln))
        for col, half, tail in ((pal.balsam, 3.6, 0.8), (pal.amber, 2.8, 0.3), (pal.white, 1.3, 0.0)):
            left, right = [], []
            for i, ((x, y), (nx, ny)) in enumerate(zip(pts, normals)):
                w = (tail + (half - tail) * (i / (n - 1)) ** 0.7) * s     # thin tail, thick at the hand
                left.append((x + nx * w, y + ny * w))
                right.append((x - nx * w, y - ny * w))
            pygame.draw.polygon(hd, col, left + right[::-1])
            pygame.draw.circle(hd, col, pts[-1], round(half * s))

    def draw_bubble(self, g):
        """The tante's speech bubble pops open from its tail and shrinks away when she is done."""
        r, pal = self.rules, g.pal
        w = g.text_width(r.bubble) + 8
        k = min(ease_out_back(self.bubble_age / 0.16), clamp01(r.bubble_t / 0.08))
        if k >= 0.999:
            self._bubble_on(g.lo, g, 0, 0, w)
            return
        if k <= 0.05:
            return
        surf = pygame.Surface((w + 4, 26), pygame.SRCALPHA, 32)
        self._bubble_on(surf, g, -62, -54, w)
        sw, sh = max(1, round(surf.get_width() * k)), max(1, round(surf.get_height() * k))
        surf = pygame.transform.scale(surf, (sw, sh))
        g.lo.blit(surf, (62, round(78 - 24 * k)))      # grows out of the tail's tip at (62, 78)

    def _bubble_on(self, dst, g, ox, oy, w):
        pal = g.pal
        pygame.draw.rect(dst, pal.balsam, (64 + ox, 54 + oy, w + 2, 18))
        pygame.draw.rect(dst, pal.plaster, (65 + ox, 55 + oy, w, 16))
        pygame.draw.polygon(dst, pal.plaster, [(66 + ox, 70 + oy), (74 + ox, 70 + oy), (62 + ox, 78 + oy)])
        dst.blit(font.render(self.rules.bubble, pal.balsam, 1), (69 + ox, 57 + oy))

    def _crowd_hint(self, g, ready, clock):
        """Tell the people standing behind the player that they can join in."""
        if getattr(self, "watchers", 0) and ready and int(clock * 2) % 4:
            g.text(self.ctx.t("crowd.hint"), 160, 168, self.ctx.pal.plaster, align="center",
                   shadow=self.ctx.pal.balsam, layer="hd")

    def draw_order(self, g):
        """The customer's order: a card with what the dish needs. Pieces still
        missing are faint, pieces already cut are solid."""
        r, pal, o = self.rules, g.pal, self.rules.order
        pieces = [(k, i < o["have"][k]) for k, n in o["need"].items() for i in range(n)]
        w = max(g.text_width(self.ctx.t("hud.order")) + 6, len(pieces) * 18 + 22 + 6)
        box = pygame.Rect(3, 20, w, 32)
        pygame.draw.rect(g.lo, pal.balsam, box.inflate(2, 2))
        pygame.draw.rect(g.lo, pal.plaster, box)
        g.text(self.ctx.t("hud.order"), box.x + 3, box.y + 1, pal.carmine)
        for i, (kind, got) in enumerate(pieces):
            g.sprite(self.ctx.image(f"hd/{kind}.png"), box.x + 11 + i * 18, box.y + 22, h=15,
                     alpha=255 if got else 80)
        g.sprite(self.ctx.image(f"hd/{o['name']}.png"), box.right - 12, box.y + 22, h=16, alpha=80)

    def draw_sign(self, g):
        """The PĀRTRAUKUMS board slams down on its chains."""
        r, pal, s = self.rules, g.pal, g.scale
        t = min(1.0, r.state_t / 0.35)
        bounce = math.sin(max(0.0, r.state_t - 0.35) * 18) * 6 * math.exp(-max(0.0, r.state_t - 0.35) * 6)
        y = -60 + 106 * t * t - bounce
        box = pygame.Rect(60 * s, int(y * s), 200 * s, 56 * s)
        for cx in (80, 240):
            pygame.draw.line(g.hd, pal.balsam, (cx * s, 0), (cx * s, box.top), 2 * s)
        pygame.draw.rect(g.hd, pal.balsam, box.inflate(4 * s, 4 * s))
        pygame.draw.rect(g.hd, pal.carmine, box)
        pygame.draw.rect(g.hd, pal.plaster, box.inflate(-6 * s, -6 * s))
        g.text(self.ctx.t("sign"), 160, y + 8, pal.carmine, scale=2, align="center", layer="hd")
        g.text(self.ctx.t("hud.bill") + " " + self.ctx.t("hud.sum", sum=money(r.score)), 160, y + 36,
               pal.balsam, align="center", layer="hd")
