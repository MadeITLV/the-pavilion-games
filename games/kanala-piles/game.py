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
from .rules import Round

U = 4.0                                   # rules units per lo unit

SPRITE = {"PILE": "pile.png", "ATRA": "pile_atra.png", "ZELTA": "pile_zelta.png",
          "GUMIJA": "gumijas_pile.png", "BATONS": "batons.png", "GULBIS": "gulbis.png"}

# rules sound key -> our own sound file, then the engine built-in to fall back on
SOUND = {"pek": ("pek", "coin"), "zelta": ("pek", "fanfare"), "pikst": ("pikst", "blip"),
         "bled": ("pikst", "blip"), "plunks": ("plunks", "miss"), "sods": ("sss", "lose"),
         "aizbega": ("pek", "jump"), "sakums": (None, "blip"), "svilpe": (None, "hit"),
         "maize": (None, "blip"), "serija": (None, "coin"), "zelta_nak": (None, "blip")}

SIDES = {"left": "L", "right": "R"}


class KanalaPiles(Game):
    def start(self, ctx):
        self.ctx = ctx
        self.round = Round(ctx.seed)
        self.round.rng = ctx.rng
        self.hands = {"L": None, "R": None}

    def format_score(self, n):
        one = n % 10 == 1 and n % 100 != 11
        return f"{n} PĪLE" if one else f"{n} PĪLES"

    # ------------------------------------------------------------ update
    def update(self, dt, inp):
        r = self.round
        lunges = set()
        for side, hand in SIDES.items():
            p = inp.pointer(side)
            self.hands[hand] = (p.x * U, p.y * U) if p.tracked else None
        for ev in inp.events:
            if ev.action == "TVER" and getattr(ev, "kind", "fire") == "fire":
                hand = SIDES.get(ev.side)
                if hand is None:                       # no side given: use the hand nearest the event
                    hand = self._nearest_hand(ev)
                if hand:
                    lunges.add(hand)
        r.update(dt, self.hands, lunges)
        for key in r.sounds:
            self._sound(key)
        if r.done:
            res = r.result()
            return Result(res["score"], detail=res["details"])
        return None

    def _nearest_hand(self, ev):
        best, best_d = None, None
        for hand, pos in self.hands.items():
            if pos is None:
                continue
            d = 0.0 if ev.x is None else math.hypot(pos[0] - ev.x * U, pos[1] - ev.y * U)
            if best_d is None or d < best_d:
                best, best_d = hand, d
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
        g.lo.blit(img("backdrop.png"), (0, 0))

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
                pygame.draw.ellipse(g.lo, pal.lite(pal.tram, 0.45), rect, 1)

        for s in sorted(r.swimmers, key=lambda s: s.y):
            bob = math.sin(s.age * 5 + s.home_y) * 0.6
            tilt = 0
            if s.scared > 0:
                tilt = -12 * s.facing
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
        g.sprite(img("grozs.png"), bx, by, h=44, anchor="midbottom")
        g.text(ctx.t("hud.groza", n=r.score), bx, by - 16, pal.plaster, align="center",
               shadow=pal.balsam, layer="hd")

        # hands: thumbs point inward, a grab closes the fist and shrinks it (it went forward)
        for hand, pos in self.hands.items():
            if not pos or r.phase == "BEIGAS":
                continue
            grabbing = r.grab[hand] > 0
            name = "roka_tver.png" if grabbing else "roka.png"
            h = 62 if grabbing else 75
            g.sprite(img(name), pos[0] / U, pos[1] / U - h * 0.18, h=h, flip=(hand == "R"))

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

    def _hud(self, g):
        r, ctx, pal = self.round, self.ctx, g.pal
        if r.phase == "SPELE":
            low = r.left <= 10
            g.text(ctx.t("hud.laiks", s=int(math.ceil(r.left))), 4, 3,
                   pal.lite(pal.carmine, 0.45) if low else pal.plaster, shadow=pal.balsam, layer="hd")
            if ctx.record is not None:
                g.text(ctx.t("hud.rekords", n=ctx.record), 316, 3, pal.amber, align="right",
                       shadow=pal.balsam, layer="hd")
            best = ctx.players[0].best if ctx.players else None
            if best is not None:
                g.text(ctx.t("hud.tavs", n=best), 316, 165, pal.plaster, align="right",
                       shadow=pal.balsam, layer="hd")
        if r.banner and r.phase != "BEIGAS":
            g.text(ctx.t("banner." + r.banner[0]), 160, 44, pal.amber, scale=2, align="center",
                   shadow=pal.balsam, layer="hd")
        if r.phase == "GATAVS":
            n = max(1, int(math.ceil(rules.COUNTDOWN - r.t)))
            g.text(ctx.t("hud.gatavs"), 160, 54, pal.plaster, scale=2, align="center",
                   shadow=pal.balsam, layer="hd")
            g.text(str(n), 160, 84, pal.amber, scale=4, align="center", shadow=pal.balsam, layer="hd")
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
