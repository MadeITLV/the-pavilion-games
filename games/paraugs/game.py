"""Paraugs: the smallest complete game. The screen calls a move, you do it.
Copy this folder to start a new game."""
import pygame
from rbg import Game, Result


class Paraugs(Game):
    ROUND = 30.0

    def start(self, ctx):
        self.ctx = ctx
        self.score = 0
        self.done = 0
        self.left = self.ROUND
        self.flash = ("", 0.0)
        self.next_call()

    def next_call(self):
        self.call = self.ctx.rng.choice(["LEC", "TUPIES"])
        self.window = 2.0
        self.wait = 0.6                    # a breath before the next call counts

    def update(self, dt, inp):
        self.left -= dt
        self.flash = (self.flash[0], self.flash[1] - dt)
        if self.left <= 0:
            return Result(self.score, detail={"moves": self.done})
        if self.wait > 0:
            self.wait -= dt
            return None
        self.window -= dt
        did = inp.fired("LEC") if self.call == "LEC" else inp.down("TUPIES")
        if did:
            gain = 10 + int(self.window * 5)
            self.score += gain
            self.done += 1
            n = self.ctx.fx.combo(window=3.0)
            self.ctx.sound("hit")
            self.ctx.combo_sound(n)
            self.ctx.fx.good(160, 66, f"+{gain}")      # sparks, ring, pop, a tiny freeze
            if self.call == "TUPIES":
                self.ctx.fx.dust(276, 150)
            self.flash = (self.ctx.t("call.good"), 0.5)
            self.next_call()
        elif self.window <= 0:
            self.ctx.sound("miss")
            self.ctx.fx.break_combo()
            self.ctx.fx.bad()                           # red flash and a shake
            self.flash = (self.ctx.t("call.late"), 0.5)
            self.next_call()
        self.squat = inp.level("TUPIES")
        return None

    def draw(self, g):
        t = self.ctx.t
        g.lo.fill(g.pal.daugava)
        pygame.draw.rect(g.lo, g.pal.concrete, (0, 140, 320, 40))
        g.text(t("hud.score", n=self.score), 4, 2, g.pal.plaster,
               scale=self.ctx.fx.bump_scale("score"))
        g.text(t("hud.time", s=max(0, int(self.left + 0.99))), 316, 2, g.pal.plaster, align="right")
        if self.ctx.record is not None:
            g.text(t("hud.record", n=self.ctx.record), 160, 2, g.pal.amber, align="center")
        if self.wait <= 0:
            g.text(t("call." + self.call), 160, 60, g.pal.amber, scale=3, align="center",
                   shadow=g.pal.balsam)
            pygame.draw.rect(g.lo, g.pal.carmine, (100, 104, int(120 * max(0, self.window) / 2.0), 4))
        if self.flash[1] > 0:
            g.text(self.flash[0], 160, 118, g.pal.verdigris, align="center")

    def abort(self):
        return Result(self.score, detail={"moves": self.done, "left_early": True})
