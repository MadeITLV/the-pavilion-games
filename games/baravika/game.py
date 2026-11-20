"""Baravika as an engine plug-in. The rules live in core.py; this file only
translates between the engine (rbg) and the rules."""
import pygame
from rbg import Game, Result

from .core import Rules, format_score

SOUNDS = {"plink": "coin", "plink3": "coin", "bzzt": "lose", "plop": "miss",
          "klik": "blip", "fanfara": "fanfare", "grab": "hit", "alnis": "blip", "ai": "miss"}


class Baravika(Game):
    def start(self, ctx):
        self.ctx = ctx
        me = ctx.players[0] if ctx.players else None
        self.rules = Rules(seed=ctx.seed, record=ctx.record or 0,
                           best=(me.best if me and me.best else 0),
                           texts=lambda key, **kw: ctx.t("b." + key, **kw))

    def format_score(self, n):
        return format_score(n).upper()

    def update(self, dt, inp):
        r = self.rules
        r.update(dt, {"lane": inp.value("JOSLA"), "squat": inp.level("TUPIES"),
                      "hands_low": inp.level("ABAS_ROKAS")})
        for s in r.sounds:
            self.ctx.sound(SOUNDS.get(s, "blip"))
        if r.finished:
            res = r.result()
            return Result(res["score"], detail=res["details"])
        return None

    def draw(self, g):
        k = g.scale
        for c in self.rules.draw():
            op = c["op"]
            if op == "rect":
                if c["w"] <= 0 or c["h"] <= 0:
                    continue
                if c["layer"] == "lo":
                    pygame.draw.rect(g.lo, c["color"], (round(c["x"]), round(c["y"]),
                                                        max(1, round(c["w"])), max(1, round(c["h"]))))
                else:
                    box = pygame.Rect(round(c["x"] * k), round(c["y"] * k),
                                      max(1, round(c["w"] * k)), max(1, round(c["h"] * k)))
                    if c.get("alpha", 255) < 255:
                        veil = pygame.Surface(box.size, pygame.SRCALPHA)
                        veil.fill((*c["color"], c["alpha"]))
                        g.hd.blit(veil, box)
                    else:
                        g.hd.fill(c["color"], box)
            elif op == "sprite":
                if c["h"] >= 1:
                    g.sprite(self.ctx.image(c["name"] + ".png"), c["x"], c["y"], h=c["h"],
                             anchor="midbottom", flip=c["flip"], alpha=c["alpha"])
            elif op == "text":
                g.text(c["text"], round(c["x"]), round(c["y"]), c["color"],
                       scale=2 if c["size"] >= 12 else 1, align=c["align"], layer="hd")
