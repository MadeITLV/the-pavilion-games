"""Kanāla pīles as an engine plug-in (contract version 1).

rules.py holds the game. This file only translates: engine input into
`Round.update`, and the round's public fields into pictures and sound.
The rules work in 1280 x 720 units, four per engine lo unit, which is also
the scale the sprites are drawn at.
"""
import math

import pygame
from rbg import Game, Result

from . import rules
from .ambient import CanalLife
from .rules import Round

U = 4.0                                   # rules units per lo unit

SPRITE = {"PILE": "pile.png", "ATRA": "pile_atra.png", "ZELTA": "pile_zelta.png",
          "GUMIJA": "gumijas_pile.png", "BATONS": "batons.png", "GULBIS": "gulbis.png"}

# rules sound key -> our own sound file, then the engine built-in to fall back on
SOUND = {"pek": ("pek", "coin"), "zelta": ("pek", "fanfare"), "pikst": ("pikst", "blip"),
         "bled": ("pikst", "blip"), "plunks": ("plunks", "miss"), "sods": ("sss", "lose"),
         "aizbega": ("pek", "jump"), "sakums": (None, "blip"), "svilpe": (None, "hit"),
         "maize": (None, "blip"), "plauks": (None, "pop"), "serija": (None, "coin"), "zelta_nak": (None, "blip")}

SIDES = {"left": "L", "right": "R"}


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
        self.life = CanalLife(ctx)                # backdrop life, its own random stream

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
                fx.splash(x, hy + 6, n=10)
                fx.pop(f"+{pts}", bx, by - 8, pal.amber, 1.5 if pts > 1 else 1.0)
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
            if r.left <= 10 and not self.hurry:
                self.hurry = True
                music = getattr(ctx, "music", None)
                if music:
                    music(hurry=True)
            if 0 < sec <= 5 and sec != self.last_n:
                fx.bump("time")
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
        if r.granny_x is not None and r.bread:
            bt = r.bread["t"]
            g.sprite(img("vecmamina.png"), r.granny_x / U - 10, 27, h=30, anchor="midbottom")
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
            bob = math.sin(s.age * 5 + s.home_y) * 0.6
            tilt = 0
            if s.scared > 0:
                tilt = -12 * s.facing
            elif s.frozen > 0:                           # startled by a clap: bolt upright, not paddling
                bob, tilt = -1.5, 10 * s.facing
            elif s.kind == "GUMIJA":
                tilt = math.sin(s.age * 3) * 8           # it only bobs, it cannot paddle
            g.sprite(img(SPRITE[s.kind]), s.x / U, s.y / U + bob + 4, anchor="midbottom",
                     flip=s.facing < 0, angle=tilt)

        for x, y, age in r.splashes:
            g.sprite(img("plunks.png"), x / U, y / U + 8, h=40 * (0.6 + age), anchor="midbottom",
                     alpha=int(255 * (1 - age / 0.5)))

        # the basket, with a few heads looking out of it
        bx, by = rules.BASKET[0] / U, 178
        for i in range(min(r.score, 4)):
            wob = math.sin(r.t * 6 + i * 1.7) * 1.2
            g.sprite(img("pile.png"), bx - 16 + i * 11, by - 30 + wob, h=18, anchor="midbottom", flip=i % 2 == 1)
        fx = self.fx
        g.sprite(img("grozs.png"), bx, by, h=44 * fx.bump_scale("basket", 1.0, 0.2, 0.3),
                 anchor="midbottom")
        g.text(ctx.t("hud.groza", n=r.score), bx, by - 16, pal.plaster, align="center",
               shadow=pal.balsam, layer="hd", scale=fx.bump_scale("score"))

        # hands: thumbs point inward, a grab closes the fist and shrinks it (it went forward)
        for hand, pos in self.hands.items():
            if not pos or r.phase == "BEIGAS":
                continue
            grabbing = r.grab[hand] > 0
            name = "roka_tver.png" if grabbing else "roka.png"
            h = 62 if grabbing else 75
            g.sprite(img(name), pos[0] / U, pos[1] / U - h * 0.18, h=h, flip=hand.startswith("R"))
            if self.n == 2:                              # a cuff in the player's colour
                k = g.scale
                pygame.draw.rect(g.hd, self._tint(hand),
                                 pygame.Rect((pos[0] / U - 7) * k, (pos[1] / U + h * 0.30) * k, 14 * k, 3 * k))

        for key, x, y, age, extra in r.floaters:
            text = ctx.t("float." + key, **extra)
            if key == "SODS" and not extra.get("lost"):
                text = text.split("!")[0] + "!"
            color = pal.amber
            if key in ("SODS", "SSS", "AIZBEGA"):
                color = pal.lite(pal.carmine, 0.45)
            elif key in ("PLUNKS", "HA") or key.startswith("GROZS"):
                color = pal.plaster
            tx = min(max(x / U, 50), 270)
            g.text(text, tx, max(4, y / U - age * 12), color, align="center", shadow=pal.balsam, layer="hd")
        for key, x, y, age, extra in r.floaters:
            if key == "SODS" and age < 0.9:
                g.sprite(img("sods.png"), x / U + 26, y / U - 6 - age * 10, h=30, angle=-12)

        self._hud(g)
        self._crowd_hint(g, r.cheer_ready, r.t)

    def _crowd_hint(self, g, ready, clock):
        """Tell the people standing behind the player that they can join in."""
        if getattr(self, "watchers", 0) and ready and int(clock * 2) % 4:
            g.text(self.ctx.t("crowd.hint"), 160, 168, self.ctx.pal.plaster, align="center",
                   shadow=self.ctx.pal.balsam, layer="hd")

    def _hud(self, g):
        r, ctx, pal = self.round, self.ctx, g.pal
        if r.phase == "SPELE":
            low = r.left <= 10
            g.text(ctx.t("hud.laiks", s=int(math.ceil(r.left))), 4, 3,
                   pal.lite(pal.carmine, 0.45) if low else pal.plaster, shadow=pal.balsam, layer="hd",
                   scale=self.fx.bump_scale("time"))
            if ctx.record is not None:
                g.text(ctx.t("hud.rekords", n=ctx.record), 316, 3, pal.amber, align="right",
                       shadow=pal.balsam, layer="hd")
            best = ctx.players[0].best if ctx.players else None
            if best is not None:
                g.text(ctx.t("hud.tavs", n=best), 316, 165, pal.plaster, align="right",
                       shadow=pal.balsam, layer="hd")
        if self.n == 2 and r.phase != "GATAVS":           # who put how many in the shared basket
            pygame.draw.rect(g.lo, pal.balsam, (112, 1, 96, 12))
            g.text(f"1: {r.by[0]}", 118, 3, pal.amber, shadow=pal.balsam, layer="hd")
            g.text(f"2: {r.by[1]}", 170, 3, pal.lite(pal.tram), shadow=pal.balsam, layer="hd")
        if r.banner and r.phase != "BEIGAS":
            g.text(ctx.t("banner." + r.banner[0]), 160, 44, pal.amber, scale=2, align="center",
                   shadow=pal.balsam, layer="hd")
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
        g.sprite(ctx.image("tiesnesis.png"), 72, 134, h=64, anchor="midbottom")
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
