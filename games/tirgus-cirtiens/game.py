"""Tirgus cirtiens as an engine plug-in (contract version 1).

The rules live in core.py. This file only passes the player's hands and feet
to the rules and draws what the rules hold.
"""
import math

import pygame
from rbg import Game, Result

from . import core
from .core import COUNTER_Y, FLOOR_Y, Rules, money


class TirgusCirtiens(Game):
    def start(self, ctx):
        self.ctx = ctx
        self.rules = Rules(ctx.t, rng=ctx.rng, record=ctx.record)
        self.prev = {}          # last position of each hand
        self.hands = {}         # what to draw as cursors
        self.clock = 0.0

    # ------------------------------------------------------------------ input
    def update(self, dt, inp):
        r = self.rules
        self.clock += dt
        for side in ("left", "right"):
            p = inp.pointer(side)
            if not p.tracked:
                self.prev.pop(side, None)
                self.hands.pop(side, None)
                continue
            was = self.prev.get(side)
            if was and p.speed >= r.k["cut_speed"]:
                r.swing(was[0], was[1], p.x, p.y)       # cut along the hand's real path, tick by tick
            r.hand(p.x, p.y, p.speed, dt)
            self.prev[side] = (p.x, p.y)
            self.hands[side] = (p.x, p.y, p.speed >= r.k["cut_speed"])
        for ev in inp.events:
            if ev.action == "SPERIENS":
                r.kick(ev.side or "right")
            elif ev.action == "CIRTIENS":
                self.ctx.sound("jump", 0.4)
        r.update(dt)
        for name in r.sounds:
            self.ctx.sound(name)
        r.sounds.clear()
        if r.state == "done":
            return Result(r.score, detail=r.detail(), title=self.ctx.t(r.rank_key()))
        return None

    # ------------------------------------------------------------------ drawing
    def draw(self, g):
        r, ctx, pal = self.rules, self.ctx, g.pal
        img = ctx.image
        col = lambda name: getattr(pal, name)
        if r.shake_t > 0:
            k = r.shake_t * 10
            g.shake(math.sin(self.clock * 90) * k, math.cos(self.clock * 70) * k)

        # ---- 8-bit world
        lo = g.lo
        lo.blit(img("lo/fons.png"), (0, 0))
        lo.blit(img("lo/tante_met.png" if r.throw_t > 0 or r.bubble_t > 0 and int(self.clock * 6) % 2 else "lo/tante.png"), (20, 62))
        lo.blit(img("lo/svari.png"), (250, 86))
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
        g.text(ctx.t("hud.sum", sum=money(r.score)), 272, 133, pal.balsam, align="center", layer="hd")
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
        for side, (x, y, fast) in self.hands.items():
            g.sprite(img("hd/cimds.png"), x, y, h=20 if fast else 24, flip=(side == "left"))

        # ---- words on top
        for p in r.popups:
            g.text(p.text, p.x, p.y, col(p.color), scale=p.scale, align="center", shadow=pal.balsam, layer="hd")
        if r.banner_t > 0:
            g.text(r.banner, 160, 22, pal.amber, scale=2, align="center", shadow=pal.balsam, layer="hd")
        if r.state == "intro":
            for i, key in enumerate(("intro.line1", "intro.line2", "intro.line3")):
                if r.state_t > 0.3 + i * 0.5:
                    g.text(ctx.t(key), 160, 84 + i * 14, pal.carmine if i == 2 else pal.daugava,
                           align="center", shadow=pal.plaster, layer="hd")
        if r.flash_t > 0:
            veil = pygame.Surface(g.hd.get_size(), pygame.SRCALPHA)
            veil.fill(pal.carmine + (int(160 * r.flash_t / 0.25),))
            g.hd.blit(veil, (0, 0))
        if r.state in ("end", "done"):
            self.draw_sign(g)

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
