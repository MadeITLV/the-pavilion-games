"""Tirgus cirtiens as an engine plug-in (contract version 1).

The rules live in core.py. This file only passes the player's hands and feet
to the rules and draws what the rules hold.
"""
import math
import random

import pygame
from rbg import Game, Result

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
        """The pavilions from fons.png with its painted sky and clouds cut away."""
        if self._halls is None:
            pal = self.ctx.pal
            im = self.ctx.image("lo/fons.png").copy()
            px = pygame.PixelArray(im)
            px.replace(pal.lite(pal.plaster, 0.2), (0, 0, 0, 0))
            px.replace((255, 255, 255), (0, 0, 0, 0))
            del px
            self._halls = im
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
        """The scale's needle quivers on its pivot (the dial is lo/svari.png at 250, 86)."""
        lo, pal = g.lo, g.pal
        lo.fill(pal.plaster, (266, 90, 8, 11))
        a = max(-0.9, min(0.9, self.needle + 0.04 * math.sin(self.t * 23)))
        px, py = 270, 100
        tip = (px + math.sin(a) * 9, py - math.cos(a) * 9)
        pygame.draw.line(lo, pal.carmine, (px, py), tip, 2)
        lo.fill(pal.balsam, (269, 99, 2, 2))


class TirgusCirtiens(Game):
    def start(self, ctx):
        self.ctx = ctx
        self.n = len(ctx.players)        # 2: both work the same counter, one till
        self.rules = Rules(ctx.t, rng=ctx.rng, record=ctx.record, players=self.n)
        self.prev = {}          # last position of each hand
        self.hands = {}         # what to draw as cursors
        self.clock = 0.0
        self.shown_score = 0
        self.banner_seen = ""
        self.sign_landed = False
        self.intro_ticks = 0
        self.last_tick = None
        self.life = Life(ctx)

    # ------------------------------------------------------------------ input
    def update(self, dt, inp):
        r = self.rules
        self.clock += dt
        for i, pl in enumerate(inp.players[:self.n]):
            for side in ("left", "right"):
                hand = (i, side)
                p = pl.pointer(side)
                if not p.tracked:
                    self.prev.pop(hand, None)
                    self.hands.pop(hand, None)
                    continue
                was = self.prev.get(hand)
                if was and p.speed >= r.k["cut_speed"]:
                    if r.swing(was[0], was[1], p.x, p.y):    # cut along the hand's real path, tick by tick
                        self.ctx.sound("swish", 0.5)
                r.hand(p.x, p.y, p.speed, dt)
                self.prev[hand] = (p.x, p.y)
                self.hands[hand] = (p.x, p.y, p.speed >= r.k["cut_speed"])
            for ev in pl.events:
                if ev.action == "SPERIENS":
                    r.kick(ev.side or "right")
                elif ev.action == "CIRTIENS":
                    self.ctx.sound("swish", 0.3)
        crowd = getattr(inp, "crowd", None)          # people behind the player can send a gift
        self.watchers = crowd.count if crowd else 0
        if crowd and (crowd.cheered or crowd.jumps):
            r.cheer()
        r.update(dt)
        self.life.update(dt, r.throw_t > 0)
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
                ctx.combo_sound(n, 0.6)
                if info["low"]:                     # a kick: the foot meets a melon
                    fx.dust(x, FLOOR_Y + 8, 10, width=18)
                    ctx.sound("thud", 0.9)
                    ctx.sound("crunch", 0.5)
                    fx.shake(0.12)
                else:
                    ctx.sound("chop", 0.9, pitch=min(n, 6) - 1)
                if info["bonus"]:
                    ctx.sound("coin")
                    fx.burst(x, y, pal.amber, 18, 110)
                if info["streak"] >= 3:
                    fx.pop(f"x{info['streak']}", x, y - 22, pal.amber, scale=1.5, life=0.7)
            elif kind == "bumba":
                fx.break_combo()
                fx.bad(x, y)
                fx.sparks(x, y, pal.amber, 14, 150)
                fx.hitstop(0.09)
                ctx.sound("hurt")
                ctx.sound("thud", 0.8, pitch=-6)
            elif kind == "drop":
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
            elif kind == "sale":                     # closing sale: the market goes wild
                fx.confetti(n=30)
                fx.shake(0.2)
                ctx.sound("fanfare")
                if hasattr(ctx, "music"):
                    ctx.music(hurry=True)
            elif kind == "finish":
                if info["reason"] == "lives":
                    fx.shake(0.5)
                    fx.flash(pal.carmine, 0.3, 120)
                    ctx.sound("lose")
                else:
                    fx.confetti()
                    ctx.sound("fanfare")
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
        lo.blit(img("lo/tante_met.png" if r.throw_t > 0 or r.bubble_t > 0 and int(self.clock * 6) % 2 else "lo/tante.png"), (20, 62))
        lo.blit(img("lo/svari.png"), (250, 86))
        self.life.draw_needle(g)
        if r.bubble_t > 0:
            w = g.text_width(r.bubble) + 8
            pygame.draw.rect(lo, pal.balsam, (64, 54, w + 2, 18))
            pygame.draw.rect(lo, pal.plaster, (65, 55, w, 16))
            pygame.draw.polygon(lo, pal.plaster, [(66, 70), (74, 70), (62, 78)])
            g.text(r.bubble, 69, 57, pal.balsam)
        for i in range(r.k["lives"]):
            lo.blit(img("lo/kaste.png" if i < r.lives else "lo/kaste_tuksa.png"), (4 + i * 16, 4))
        tcol = pal.carmine if r.time_left < 10 and int(self.clock * 4) % 2 else pal.balsam
        g.text(ctx.t("hud.time", s=math.ceil(r.time_left)), 160, 4, tcol, align="center")
        if r.record:
            g.text(ctx.t("hud.record", sum=money(r.record)), 316, 4, pal.daugava, align="right")
        if r.sale and r.state == "play" and int(self.clock * 5) % 2:
            g.text(ctx.t("hud.double"), 160, 16, pal.carmine, scale=2, align="center")
        if r.order and r.state == "play":
            self.draw_order(g)

        # ---- goods in the air, then the counter in front of them
        for it in r.items:
            if not it.low:
                wig = math.sin(self.clock * 30) * 8 if it.purr > 0 else 0
                g.sprite(img(f"hd/{it.kind}.png"), it.x, it.y, angle=it.rot + wig)
        g.sprite(img("hd/lete_hd.png"), 160, 90)
        g.text(ctx.t("hud.sum", sum=money(r.score)), 272, 133, pal.balsam, align="center", layer="hd",
               scale=ctx.fx.bump_scale("score", 1.0, 0.5))
        for i, name in enumerate(r.dishes):
            newest = i == len(r.dishes) - 1
            h = 26 * (1 + 0.5 * r.dish_pop / 0.4) if newest else 26
            g.sprite(img(f"hd/{name}.png"), 92 + i * 32, COUNTER_Y + 2, h=h, anchor="midbottom")
        for it in r.items:
            if it.low:
                g.sprite(img(f"hd/{it.kind}.png"), it.x, it.y, h=34 if it.kind == "arbuzs" else 26, angle=it.rot)
        for p in r.pieces:
            a = int(255 * max(0.0, min(1.0, p.life / 0.3)))
            g.sprite(img(f"hd/{p.image}.png"), p.x, p.y, h=p.h, angle=p.rot, alpha=a)

        # ---- the hands
        s = g.scale
        if len(r.trail) >= 2:
            pts = [(x * s, y * s) for x, y, _ in r.trail]
            pygame.draw.lines(g.hd, pal.amber, False, pts, 4 * s)
            pygame.draw.lines(g.hd, pal.white, False, pts, 2 * s)
        for (i, side), (x, y, fast) in self.hands.items():
            g.sprite(img("hd/cimds.png"), x, y, h=20 if fast else 24, flip=(side == "left"))
            if self.n == 2:                              # a cuff in the player's colour
                pygame.draw.rect(g.hd, pal.lite(pal.tram) if i else pal.amber,
                                 pygame.Rect((x - 5) * s, (y + 10) * s, 10 * s, 3 * s))

        # ---- words on top (popups, shake and the red flash are ctx.fx's now: see feel())
        if r.banner_t > 0:
            g.text(r.banner, 160, 22, pal.amber, scale=ctx.fx.bump_scale("banner", 2.0, 0.4, 0.3),
                   align="center", shadow=pal.balsam, layer="hd")
        if r.state == "intro":
            for i, key in enumerate(("intro.line1", "intro.line2", "intro.line3")):
                if r.state_t > 0.3 + i * 0.5:
                    g.text(ctx.t(key), 160, 84 + i * 14, pal.carmine if i == 2 else pal.daugava,
                           align="center", shadow=pal.plaster, layer="hd")
        self._crowd_hint(g, r.cheer_ready, self.clock)
        if r.state in ("end", "done"):
            self.draw_sign(g)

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
