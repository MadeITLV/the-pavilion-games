"""Kanāla pīles as an engine plug-in (contract version 1).

rules.py holds the game. This file only translates: engine input into
`Round.update`, and the round's public fields into pictures and sound.
The rules work in 1280 x 720 units, four per engine lo unit, which is also
the scale the sprites are drawn at.
"""
import math
import os
import random

import pygame
from rbg import Game, Result
from rbg.juice import ease_out_cubic, punch

from . import rules
from .ambient import CanalLife
from .anim import Stretch, Blinker, Clocks, breathe, land, recoil, wobble, pop_in
from .rules import Round

SLAP = 1.2                                # hand speed, arm lengths a second, that catches the duck it lands on
U = 4.0                                   # rules units per lo unit

SPRITE = {"PILE": "pile.png", "ATRA": "pile_atra.png", "ZELTA": "pile_zelta.png",
          "GUMIJA": "gumijas_pile.png", "BATONS": "batons.png", "GULBIS": "gulbis.png"}

# rules sound key -> our own sound file, then the engine built-in to fall back on
SOUND = {"pek": ("pek", "coin"), "zelta": ("pek", "fanfare"), "pikst": ("pikst", "blip"),
         "bled": ("pikst", "blip"), "plunks": ("plunks", "miss"), "sods": ("sss", "lose"),
         "aizbega": ("pek", "jump"), "sakums": (None, "blip"), "svilpe": (None, "hit"),
         "maize": (None, "blip"), "plauks": (None, "pop"), "serija": (None, "coin"), "zelta_nak": (None, "blip")}

SIDES = {"left": "L", "right": "R"}
CATCH_KEYS = ("NOKERTA", "ATRA", "ZELTA", "DUBULTA", "KOPA", "SERIJA")


class KanalaPiles(Game):
    def start(self, ctx):
        self.ctx = ctx
        self.n = len(ctx.players)                      # 1, or 2: four hands, one basket
        self.round = Round(ctx.seed, players=self.n)
        self.round.rng = ctx.rng
        self.hands = {h: None for i in range(self.n) for h in rules.hand_names(i)}
        self.fx = ctx.fx
        self.prev_score = 0
        self.last_n = None
        self.hurry = False
        self.wake_t = 0.0
        assets = os.path.join(os.path.dirname(__file__), "assets")
        for name in sorted(os.listdir(assets)):   # load every picture now, not on its first frame
            if name.endswith(".png"):
                ctx.image(name)
        self.life = CanalLife(ctx)                # backdrop life, its own random stream
        # character animation: draw-time only, its own random stream
        self.arng = random.Random()
        self.st = Stretch()
        self.blink = Blinker(self.arng, every=(2.0, 4.5))
        self.clk = Clocks()
        self.at = 0.0
        self.ghosts = []                          # caught ducks on their way to the basket
        self.duck_fx = {}                         # id(swimmer) -> {"hop": age, "hit": age}
        self.granny_seen = None                   # (x, age since she left) for her fade-out
        self.lines_seen = 0
        self.hour_seen = 0                        # hours whose norm was met, to see a new one
        self.norm_met = False                     # this hour's norm already reached

    def format_score(self, n):
        one = n % 10 == 1 and n % 100 != 11
        return f"{n} PĪLE" if one else f"{n} PĪLES"

    # ------------------------------------------------------------ update
    def update(self, dt, inp):
        r = self.round
        self.life.tick(dt)
        lunges = set()
        for i, pl in enumerate(inp.players[:self.n]):
            names = dict(zip(("left", "right"), rules.hand_names(i)))
            for side, hand in names.items():
                p = pl.pointer(side)
                self.hands[hand] = (p.x * U, p.y * U) if p.tracked else None
                # A slap counts too: a hand that arrives on a duck while still moving has caught
                # it, whatever the direction. The engine's grab gesture (a dive that stops, or a
                # thrust at the camera) is easy to do slightly wrong, and then nothing happened.
                if p.tracked and p.speed >= SLAP and r.grab.get(hand, 1) <= 0 and r.phase == "SPELE":
                    hx, hy = self.hands[hand]
                    if any(((sw.x - hx) / (rules.GRAB_RX * 0.6)) ** 2 + ((sw.y - hy) / (rules.GRAB_RY * 0.7)) ** 2 < 1.0
                           for sw in r.swimmers if not sw.gone):
                        lunges.add(hand)
            for ev in pl.events:
                if ev.action == "TVER" and getattr(ev, "kind", "fire") == "fire":
                    hand = names.get(ev.side)
                    if hand is None:                   # no side given: use this player's hand nearest the event
                        hand = self._nearest_hand(ev, names.values())
                    if hand:
                        lunges.add(hand)
            clap = pl.fired("SASIT")
            if clap:
                r.clap(clap.x * U if clap.x is not None else rules.W / 2)
        ready = {h for h in lunges if r.grab.get(h, 1) <= 0 and self.hands.get(h)}
        phase = r.phase
        crowd = getattr(inp, "crowd", None)          # people behind the player can send a gift
        self.watchers = crowd.count if crowd else 0
        if crowd and (crowd.cheered or crowd.jumps):
            r.cheer()
        r.update(dt, self.hands, lunges)
        for key in r.sounds:
            self._sound(key)
        self._feel(dt, ready, phase)
        self._animate(dt, ready)
        if r.done:
            return self._result()
        return None

    def _result(self, **more):
        res = self.round.result()
        return Result(res["score"], detail=dict(res["details"], **more),
                      scores=res["details"]["by"] if self.n == 2 else None)

    def abort(self):
        return self._result(left_early=True)

    def _tint(self, hand):
        """Player one is amber, player two light blue, as everywhere in the engine."""
        pal = self.ctx.pal
        return pal.lite(pal.tram) if rules.owner(hand) else pal.amber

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

    def _nearest_hand(self, ev, among):
        best, best_d = None, None
        for hand in among:
            pos = self.hands.get(hand)
            if pos is None:
                continue
            d = 0.0 if ev.x is None else math.hypot(pos[0] - ev.x * U, pos[1] - ev.y * U)
            if best_d is None or d < best_d:
                best, best_d = hand, d
        return best

    # ------------------------------------------------------------ game feel
    def _feel(self, dt, lunged, was):
        """Effects from what the round did this update. The rules leave a floater
        where each thing happened, so new floaters (age 0) are this frame's events."""
        r, fx, pal, ctx = self.round, self.fx, self.ctx.pal, self.ctx
        bx, by = rules.BASKET[0] / U, 178 - 34
        for hand in lunged:
            if r.phase == "SPELE":
                ctx.sound("swish", 0.35)
        new = [f[0] for f in r.floaters if f[3] == 0.0]
        self._tell_flow(hits=sum(new.count(k) for k in ("NOKERTA", "ATRA", "ZELTA")),
                        misses=sum(new.count(k) for k in ("PLUNKS", "GUMIJA", "BATONS", "SODS")))
        for key, x, y, age, extra in r.floaters:
            if age != 0.0:
                continue
            x, y = x / U, y / U
            if key in ("NOKERTA", "ATRA", "ZELTA"):
                hy = y + 10                                 # the floater sits above the hand
                pts = rules.KINDS[{"NOKERTA": "PILE", "ATRA": "ATRA", "ZELTA": "ZELTA"}[key]][0]
                n = fx.combo(window=3.0)
                if key == "ZELTA":
                    fx.big(x, hy, None, pal.amber)
                    fx.confetti(n=70, colors=(pal.amber, pal.plaster, pal.white))
                else:
                    fx.good(x, hy, None, pal.verdigris if key == "ATRA" else pal.amber)
                    fx.ring(x, hy, 4, 26, pal.plaster, 0.28, 2)      # the slap lands: a wide white ring
                    fx.shake(0.12)
                    fx.hitstop(0.05)
                fx.splash(x, hy + 6, n=10)
                fx.pop(f"+{pts}", bx, by - 8, pal.amber, 2.0 if pts > 1 else 1.5)
                fx.burst(bx, by, pal.plaster, 6, 40)
                fx.bump("basket")
                ctx.combo_sound(n)
                if n >= 3:
                    fx.pop(f"X{n}", x + 24, hy - 2, pal.plaster, 1 + min(n, 8) * 0.12, rise=14)
                if n in (5, 10, 15) and not r.banner:
                    fx.banner(f"KOMBO X{n}", pal.amber, 2.0, 1.0, y=136)
                    ctx.sound("power", 0.6)
            elif key in ("GUMIJA", "BATONS"):
                fx.break_combo()
                hy = y + 10
                fx.burst(x, hy, pal.amber if key == "GUMIJA" else pal.brick, 10, 60, gravity=200)
                fx.ring(x, hy, 3, 18, pal.lite(pal.carmine, 0.45))
                fx.shake(0.2)
                ctx.sound("boing" if key == "GUMIJA" else "thud", 0.6)
            elif key == "SSS":
                # white feathers fly off the swan
                fx.shards(x, y + 26, pal.plaster, 8, 90)
                fx.burst(x, y + 26, pal.white, 10, 70, gravity=60)
            elif key == "SODS":
                fx.break_combo()
                fx.bad(x, y + 10)
                fx.hitstop(0.06)
                if extra.get("lost"):
                    fx.pop("-1", bx, by - 8, pal.lite(pal.carmine, 0.45), rise=-10)
                    fx.bump("basket")
                ctx.sound("hurt", 0.6)
            elif key == "PLUNKS":
                fx.break_combo()
                fx.splash(x, y + 15, n=18)
                fx.shake(0.1)
            elif key == "AIZBEGA":
                fx.splash(bx + 18, (rules.WATER_BOTTOM - 40) / U, n=12)
                fx.pop("-1", bx, by - 8, pal.lite(pal.carmine, 0.45), rise=-10)
                fx.bump("basket")
                ctx.sound("quack", 0.6)
        if r.phase == "SPELE" and r.hour > self.hour_seen:    # the hour is over and the norm was met
            self.hour_seen = r.hour
            self.norm_met = False
            fx.flash(pal.amber, 0.2, 80)
            fx.confetti(n=70, colors=(pal.amber, pal.plaster, pal.white))
            fx.ring(44, 20, 4, 40, pal.amber, 0.5, 2)
            fx.pop(f"+{rules.NORM_POINTS}", bx, by - 12, pal.amber, 2.0, life=1.3)
            fx.bump("norm")
            fx.bump("basket")
            ctx.sound("fanfare", 0.6)
            for i in range(rules.NORM_POINTS):               # the warden tips his own ducks in
                self.ghosts.append(dict(name="pile", x0=300 - i * 14, y0=-12, x1=bx, y1=178 - 30,
                                        age=-0.12 * i, life=0.55))
        elif r.phase == "SPELE" and not self.norm_met and r.hour_caught >= r.norm:
            self.norm_met = True                              # enough for this hour: the rest is extra
            fx.ring(44, 20, 4, 34, pal.amber, 0.45, 2)
            fx.burst(44, 20, pal.amber, 14, 70)
            fx.pop(ctx.t("hud.norma_ir"), 64, 34, pal.amber, 1.5, life=1.1, rise=8)
            fx.bump("norm")
            ctx.sound("chime", 0.7)
        if r.score != self.prev_score:
            fx.bump("score")
            self.prev_score = r.score

        if r.phase == "GATAVS":
            n = max(1, int(math.ceil(rules.COUNTDOWN - r.t)))
            if n != self.last_n:
                self.last_n = n
                fx.bump("count")
                ctx.sound("count", 0.6)
        elif was == "GATAVS":                                # go!
            fx.ring(160, 52, 6, 80, pal.amber, 0.5, 2)
            fx.flash(pal.plaster, 0.12, 60)
            ctx.sound("go", 0.6)
        elif r.phase == "SPELE":
            sec = int(math.ceil(r.left))
            if (r.left <= 10) != self.hurry:                 # the last seconds of every hour
                self.hurry = r.left <= 10
                music = getattr(ctx, "music", None)
                if music:
                    music(hurry=self.hurry)
            if 0 < sec <= 5 and sec != self.last_n:
                fx.bump("time")
                if not self.norm_met:
                    fx.bump("norm")                          # short of the norm: it shouts with the clock
                ctx.sound("count", 0.5, 0 if sec > 1 else 5)
            self.last_n = sec
            if r.bread and 0.6 - dt <= r.bread["t"] - dt < 0.6 <= r.bread["t"]:
                fx.splash(r.bread["x"] / U, r.bread["y"] / U + 6, n=14)   # the loaf hits the water
                ctx.sound("splash", 0.4, 3)
            # wakes: fleeing ducks throw spray, the golden one sparkles
            self.wake_t -= dt
            if self.wake_t <= 0:
                self.wake_t = 0.09
                for s in r.swimmers:
                    sx, sy = s.x / U, s.y / U + 4
                    if not -10 < sx < 330:
                        continue
                    if s.scared > 0:
                        fx.burst(sx - s.facing * 8, sy, pal.lite(pal.tram, 0.5), 2, 30,
                                 life=0.3, gravity=200, size=1)
                    if s.kind == "ZELTA":
                        fx.burst(sx, sy - 10, pal.amber, 1, 20, life=0.4, gravity=-10, size=1)
        if r.phase == "BEIGAS" and was == "SPELE":           # the whistle; the basket is opened
            fx.break_combo()
            fx.splash(bx + 20, (rules.WATER_BOTTOM - 40) / U, n=24)
            fx.flash(pal.plaster, 0.15, 70)
            ctx.sound("bell", 0.6)
            rec = ctx.record
            if r.score > 0 and rec is not None and r.score > rec:
                fx.confetti(n=90)
                fx.banner(ctx.t("hud.rekords", n=r.score), pal.amber, 2.5, 2.4, y=30)
                ctx.sound("fanfare", 0.7)
        if r.phase == "BEIGAS" and r.t - dt < 1.2 <= r.t:     # the judge takes the floor
            fx.ring(72, 110, 4, 40, pal.amber, 0.4, 2)
            ctx.sound("quack", 0.7, -5)

    # ------------------------------------------------------------ animation
    def _animate(self, dt, lunged):
        """Clocks for draw-time animation. Reads the round, never changes it."""
        r = self.round
        self.at += dt
        self.clk.tick(dt)
        self.blink.tick(dt)
        for hand in lunged:
            self.clk.start("lunge_" + hand)
        alive = {}
        for sw in r.swimmers:
            d = self.duck_fx.get(id(sw)) or {"sw": sw, "hop": 99.0, "hit": 99.0, "was_frozen": False}
            if d["sw"] is not sw:
                d = {"sw": sw, "hop": 99.0, "hit": 99.0, "was_frozen": False}
            d["hop"] += dt
            d["hit"] += dt
            if sw.frozen > 0 and not d["was_frozen"]:
                d["hop"] = 0.0                       # a clap: a jump of surprise
            d["was_frozen"] = sw.frozen > 0
            alive[id(sw)] = d
        self.duck_fx = alive
        for key, x, y, age, extra in r.floaters:
            if age != 0.0:
                continue
            if key in ("NOKERTA", "ATRA", "ZELTA"):
                hand = self._hand_near(x, y + 40)
                if hand:
                    self.clk.start("catch_" + hand)
                self.clk.start("basket_catch")
                name = {"NOKERTA": "pile", "ATRA": "pile_atra", "ZELTA": "pile_zelta"}[key]
                self.ghosts.append(dict(name=name, x0=x / U, y0=y / U + 14, x1=rules.BASKET[0] / U,
                                        y1=178 - 30, age=0.0, life=0.4))
            elif key in ("GUMIJA", "BATONS"):
                hand = self._hand_near(x, y + 40)
                if hand:
                    self.clk.start("yuck_" + hand)
            elif key == "SSS":
                sw = min((s for s in r.swimmers if s.kind == "GULBIS"),
                         key=lambda s: abs(s.x - x) + abs(s.y - y), default=None)
                if sw is not None and id(sw) in self.duck_fx:
                    self.duck_fx[id(sw)]["hit"] = 0.0
            elif key == "AIZBEGA":
                self.clk.start("basket_escape")
        if r.granny_x is not None:
            self.granny_seen = [r.granny_x, -1.0]
        elif self.granny_seen is not None:
            if self.granny_seen[1] < 0:
                self.granny_seen[1] = 0.0
            self.granny_seen[1] += dt
            if self.granny_seen[1] > 0.3:
                self.granny_seen = None
        if r.phase == "BEIGAS":
            n = (r.t >= 1.2) + (r.t >= 2.0) + (r.t >= 2.8)
            if n > self.lines_seen:
                self.lines_seen = n
                self.clk.start("judge_line")
        keep = []
        for gh in self.ghosts:
            gh["age"] += dt
            if gh["age"] < gh["life"]:
                keep.append(gh)
        self.ghosts = keep

    def _hand_near(self, x, y):
        best, bd = None, None
        for hand, pos in self.hands.items():
            if pos is None:
                continue
            d = math.hypot(pos[0] - x, pos[1] - y)
            if bd is None or d < bd:
                best, bd = hand, d
        return best

    def _sound(self, key):
        own, builtin = SOUND.get(key, (None, "blip"))
        try:
            self.ctx.sound(own or builtin)
        except Exception:
            if own:
                self.ctx.sound(builtin)

    # ------------------------------------------------------------ draw
    def draw(self, g):
        r, ctx, pal = self.round, self.ctx, g.pal
        img = ctx.image
        self.life.backdrop_layer(g)               # the backdrop, with clouds, windows, glints, a cyclist
        self.life.birds(g)

        # the granny and her bread
        st = self.st
        if r.granny_x is not None and r.bread:
            bt = r.bread["t"]
            # pops up behind the railing, winds up, throws, settles
            p = pop_in(bt, 0.25)
            if bt < 0.18:
                ang = 9 * ease_out_cubic(bt / 0.18)                    # leans back
            elif bt < 0.4:
                ang = 9 - 21 * ease_out_cubic((bt - 0.18) / 0.22)      # and throws
            else:
                ang = -12 * max(0.0, 1 - (bt - 0.4) / 0.5) + math.sin(self.at * 2.2) * 1.5
            bx_, by_ = breathe(self.at, 0.5, 1.5, 0.02)
            st.draw(g, img("vecmamina.png"), r.granny_x / U - 10, 27, 30, bx_ * p, by_ * p, angle=ang)
        elif self.granny_seen is not None and self.granny_seen[1] >= 0:
            a = self.granny_seen[1] / 0.3                                # ducks back down
            st.draw(g, img("vecmamina.png"), self.granny_seen[0] / U - 10, 27, 30, 1 + 0.1 * a, 1 - 0.6 * a,
                    alpha=255 * (1 - a))
        if r.granny_x is not None and r.bread:
            f = min(1.0, bt / 0.6)
            bx = r.granny_x / U + 4 * (1 - f)
            by = 8 + (r.bread["y"] / U - 8) * f - math.sin(f * math.pi) * 14
            if bt < rules.BREAD_T:
                g.sprite(img("maize.png"), bx, by, angle=bt * 300 if f < 1 else 0)

        # a ring on the water under each hand shows where a grab would land
        for hand, pos in self.hands.items():
            if pos and r.phase == "SPELE":
                rect = pygame.Rect(0, 0, rules.GRAB_RX * 2 / U * 0.7, rules.GRAB_RY * 2 / U * 0.5)
                rect.center = (pos[0] / U, pos[1] / U + 6)
                pygame.draw.ellipse(g.lo, self._tint(hand) if self.n == 2 else pal.lite(pal.tram, 0.45), rect, 1)

        for s in sorted(r.swimmers, key=lambda s: s.y):
            ph = s.age * 5 + s.home_y                    # each duck on its own phase
            bob = math.sin(ph) * 0.6
            tilt = math.sin(ph - 0.9) * 2.5              # rocks fore and aft as it paddles
            sx = 1 - math.sin(ph) * 0.025                # and sits a little deeper on the down beat
            sy = 1 + math.sin(ph) * 0.04
            d = self.duck_fx.get(id(s))
            if s.scared > 0:
                tilt = -12 * s.facing
                sx, sy = 1.1, 0.9                        # flat out and stretched
            elif s.frozen > 0:                           # startled by a clap: bolt upright, not paddling
                bob, tilt = -1.5, 10 * s.facing
                sx, sy = 0.94, 1.08
            elif s.kind == "GUMIJA":
                tilt = math.sin(s.age * 3) * 8           # it only bobs, it cannot paddle
                sx = sy = 1.0
            if d:
                if d["hop"] < 0.3:                       # the clap made it jump
                    bob -= math.sin(d["hop"] / 0.3 * math.pi) * 5
                elif d["hop"] < 0.6:
                    lx, ly = land(d["hop"] - 0.3, 0.3, 0.2)
                    sx, sy = sx * lx, sy * ly
                if d["hit"] < 0.6:                       # touched swan: puffs up and shakes
                    tilt += wobble(d["hit"], 0.6, 10, 30)
                    k = 0.15 * (1 - d["hit"] / 0.6)
                    sx, sy = sx * (1 + k), sy * (1 + k)
            if s.age < 0.3:
                p = pop_in(s.age, 0.3)
                sx, sy = sx * p, sy * p
            im = img(SPRITE[s.kind])
            st.draw(g, im, s.x / U, s.y / U + bob + 4, im.get_height() / 4, sx, sy,
                    flip=s.facing < 0, angle=tilt)

        for x, y, age in r.splashes:
            g.sprite(img("plunks.png"), x / U, y / U + 8, h=40 * (0.6 + age), anchor="midbottom",
                     alpha=int(255 * (1 - age / 0.5)))

        # the basket, with a few heads looking out of it
        bx, by = rules.BASKET[0] / U, 178
        clk = self.clk
        bsx, bsy = recoil(clk.age("basket_catch"), 0.35, 0.16)
        bang = wobble(clk.age("basket_escape"), 0.6, 9, 26)
        lift = 44 * (1 - bsy)
        for i in range(min(r.score, 4)):
            wob = math.sin(r.t * 6 + i * 1.7) * 1.2
            g.sprite(img("pile.png"), bx - 16 + i * 11 + bang * 0.3, by - 30 + wob + lift, h=18,
                     anchor="midbottom", flip=i % 2 == 1)
        for gh in self.ghosts:                           # a caught duck drops into the basket
            if gh["age"] < 0 or gh["age"] < gh["life"] * 0.5:
                continue                                 # (the first half flies over the hands, below)
            self._ghost(g, gh)
        fx = self.fx
        st.draw(g, img("grozs.png"), bx, by, 44, bsx * fx.bump_scale("basket", 1.0, 0.08, 0.3), bsy, angle=bang)
        g.text(ctx.t("hud.groza", n=r.score), bx, by - 16, pal.plaster, align="center",
               shadow=pal.balsam, layer="hd", scale=fx.bump_scale("score"))

        # hands: thumbs point inward, a grab closes the fist and shrinks it (it went forward)
        for hand, pos in self.hands.items():
            if not pos or r.phase == "BEIGAS":
                continue
            grabbing = r.grab[hand] > 0
            name = "roka_tver.png" if grabbing else "roka.png"
            h = 62 if grabbing else 75
            x, y = pos[0] / U, pos[1] / U - h * 0.18
            sx, sy, ang = 1.0, 1.0, 0.0
            la = clk.age("lunge_" + hand)
            if la < 0.25:                                # the fist shoots in and snaps shut
                k = math.sin(la / 0.25 * math.pi)
                sx, sy = 1 - 0.1 * k, 1 - 0.1 * k
            ca = clk.age("catch_" + hand)
            if ca < 0.35:                                # got one: the hand jerks back up with it
                y -= math.sin(min(1.0, ca / 0.12) * math.pi / 2) * 5 * (1 - ca / 0.35)
                lx, ly = recoil(ca, 0.35, 0.14)
                sx, sy = sx * lx, sy * ly
            ya = clk.age("yuck_" + hand)
            if ya < 0.5:                                 # a rubber duck or a loaf: shake it off
                ang = wobble(ya, 0.5, 14, 34)
            st.draw(g, img(name), x, y, h, sx, sy, anchor="center", flip=hand.startswith("R"), angle=ang)
            if self.n == 2:                              # a cuff in the player's colour
                k = g.scale
                pygame.draw.rect(g.hd, self._tint(hand),
                                 pygame.Rect((x - 7) * k, (pos[1] / U + h * 0.30) * k, 14 * k, 3 * k))
        for gh in self.ghosts:                           # just caught: the duck is pulled up out of the hand
            if 0 <= gh["age"] < gh["life"] * 0.5:
                self._ghost(g, gh)

        for key, x, y, age, extra in r.floaters:
            text = ctx.t("float." + key, **extra)
            if key == "SODS" and not extra.get("lost"):
                text = text.split("!")[0] + "!"
            color = pal.amber
            if key in ("SODS", "SSS", "AIZBEGA"):
                color = pal.lite(pal.carmine, 0.45)
            elif key in ("PLUNKS", "HA") or key.startswith("GROZS"):
                color = pal.plaster
            scale, lift = 1, 0
            if key in CATCH_KEYS:                        # a catch: punches in big above the fist, then settles
                scale = 1.5 * punch(age / 0.3, 0.7) if age < 0.3 else 1.5
                lift = 8
            half = g.text_width(text, scale) / 2
            tx = min(max(x / U, half + 2), 318 - half)
            g.text(text, tx, max(4, y / U - lift - age * 12), color, align="center", shadow=pal.balsam,
                   layer="hd", scale=scale)
        for key, x, y, age, extra in r.floaters:
            if key == "SODS" and age < 0.9:              # the fine slaps in, then fades
                p = pop_in(age, 0.18)
                a = 255 if age < 0.7 else 255 * (0.9 - age) / 0.2
                self.st.draw(g, img("sods.png"), x / U + 26, y / U - 6 - age * 10, 30, p, p,
                             anchor="center", angle=-12 + wobble(age, 0.4, 8, 30), alpha=a)

        self._hud(g)
        self._crowd_hint(g, r.cheer_ready, r.t)

    def _ghost(self, g, gh):
        f = gh["age"] / gh["life"]
        e = ease_out_cubic(f)
        gx = gh["x0"] + (gh["x1"] - gh["x0"]) * e
        gy = gh["y0"] + (gh["y1"] - gh["y0"]) * f * f - math.sin(f * math.pi) * 22
        self.st.draw(g, self.ctx.image(gh["name"] + ".png"), gx, gy, 27 * (1 - 0.45 * f),
                     1 + 0.15 * math.sin(f * math.pi), 1 - 0.1 * math.sin(f * math.pi),
                     anchor="center", flip=gh["x1"] < gh["x0"], angle=math.sin(f * 9) * 14)

    def _crowd_hint(self, g, ready, clock):
        """Tell the people standing behind the player that they can join in."""
        if getattr(self, "watchers", 0) and ready and int(clock * 2) % 4:
            g.text(self.ctx.t("crowd.hint"), 160, 168, self.ctx.pal.plaster, align="center",
                   shadow=self.ctx.pal.balsam, layer="hd")

    def _hud(self, g):
        r, ctx, pal = self.round, self.ctx, g.pal
        if r.phase == "SPELE":
            met = r.hour_caught >= r.norm                 # this hour's norm, under the clock
            danger = r.left <= 10 and not met             # the clock only threatens while the norm is short
            red = pal.lite(pal.carmine, 0.45)
            g.text(ctx.t("hud.laiks", s=int(math.ceil(r.left))), 4, 3,
                   red if danger else pal.amber if met else pal.plaster, shadow=pal.balsam, layer="hd",
                   plate=pal.balsam, scale=self.fx.bump_scale("time"))
            g.text(ctx.t("hud.norma", n=r.hour_caught, of=r.norm), 4, 15,
                   pal.amber if met else red if danger else pal.plaster,
                   shadow=pal.balsam, layer="hd", plate=pal.balsam, scale=self.fx.bump_scale("norm", 1.0, 0.5, 0.35))
            if ctx.record is not None:
                g.text(ctx.t("hud.rekords", n=ctx.record), 316, 3, pal.amber, align="right",
                       shadow=pal.balsam, layer="hd", plate=pal.balsam)
            best = ctx.players[0].best if ctx.players else None
            if best is not None:
                g.text(ctx.t("hud.tavs", n=best), 316, 165, pal.plaster, align="right",
                       shadow=pal.balsam, layer="hd")
        if self.n == 2 and r.phase != "GATAVS":           # who put how many in the shared basket
            pygame.draw.rect(g.lo, pal.balsam, (112, 1, 96, 12))
            g.text(f"1: {r.by[0]}", 118, 3, pal.amber, shadow=pal.balsam, layer="hd")
            g.text(f"2: {r.by[1]}", 170, 3, pal.lite(pal.tram), shadow=pal.balsam, layer="hd")
        if r.banner and r.phase != "BEIGAS":
            text = ctx.t("banner." + r.banner[0])
            scale = 2 if g.text_width(text, 2) <= 312 else 1.5    # never wider than the screen
            g.text(text, 160, 44, pal.amber, scale=scale, align="center", shadow=pal.balsam, layer="hd")
            if r.banner[0] == "NORMA":                   # what the new hour asks for
                g.text(ctx.t("hud.nakama", n=r.norm), 160, 66, pal.plaster, scale=1.5, align="center",
                       shadow=pal.balsam, layer="hd", plate=pal.balsam)
        if r.phase == "GATAVS":
            n = max(1, int(math.ceil(rules.COUNTDOWN - r.t)))
            g.text(ctx.t("hud.gatavs"), 160, 54, pal.plaster, scale=2, align="center",
                   shadow=pal.balsam, layer="hd")
            g.text(str(n), 160, 84, pal.amber, scale=self.fx.bump_scale("count", 4, 0.4, 0.3),
                   align="center", shadow=pal.balsam, layer="hd")
        if r.phase == "BEIGAS":
            self._verdict(g)

    def _verdict(self, g):
        """The judge duck reads out the result, deadpan."""
        r, ctx, pal = self.round, self.ctx, g.pal
        k = g.scale
        if r.t < 1.2:
            g.text(ctx.t("hud.beigas"), 160, 60, pal.plaster, align="center", shadow=pal.balsam, layer="hd")
            return
        panel = pygame.Rect(38 * k, 44 * k, 244 * k, 92 * k)
        pygame.draw.rect(g.hd, pal.balsam, panel.inflate(2 * k, 2 * k))
        pygame.draw.rect(g.hd, pal.daugava, panel)
        self._judge(g, r.t - 1.2, key=r.verdict_key())
        key = r.verdict_key()
        x = 108
        g.text(ctx.t("verdict." + key, n=r.score), x, 54, pal.amber, layer="hd")
        if r.t > 2.0:
            g.text(ctx.t("verdict." + key + "_B"), x, 68, pal.plaster, layer="hd")
        y = 88
        if r.t > 2.8:
            for name, n in (("sodi", r.fines), ("viltvarzi", r.fooled), ("aizbegusas", r.escaped)):
                if n:
                    g.text(ctx.t("verdict." + name, k=n), x, y, pal.concrete, layer="hd")
                    y += 13

    def _judge(self, g, t, key):
        """The judge duck: settles in, breathes, blinks, and gives each line a nod.
        A zero gets a slow shake of the head instead."""
        sx, sy = breathe(self.at, 0.0, 1.2, 0.02)
        p = pop_in(t, 0.35)
        sx, sy = sx * p, sy * p
        ang, y = 0.0, 134
        la = self.clk.age("judge_line")
        if key == "SPRIEDUMS_0" and 0.8 <= t < 2.0:
            ang = math.sin((t - 0.8) * 9) * 5 * (1 - (t - 0.8) / 1.2)
        elif la < 0.35:
            k = math.sin(la / 0.35 * math.pi)
            sx, sy = sx * (1 + 0.04 * k), sy * (1 - 0.06 * k)      # a curt nod
        name = "tiesnesis_mirkst.png" if self.blink.shut and t > 0.4 else "tiesnesis.png"
        self.st.draw(g, self.ctx.image(name), 72, y, 64, sx, sy, angle=ang)
