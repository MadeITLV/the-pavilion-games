"""Paraugs: the smallest complete game. The screen calls a move, you do it.
Copy this folder to start a new game.

It also shows the three things a game can take from the engine beyond moves:
two players (`players = [1, 2]` in game.toml), the difficulty dial (`ctx.flow`)
and the crowd (`inp.crowd`)."""
import pygame
from rbg import Game, Result


class Paraugs(Game):
    ROUND = 30.0

    def start(self, ctx):
        self.ctx = ctx
        self.n = len(ctx.players)              # 1, or 2 when a second player joined
        self.scores = [0] * self.n
        self.done = 0
        self.left = self.ROUND
        self.flash = ("", 0.0)
        self.cheer = 0.0
        self.inps = []
        self.next_call()

    @property
    def score(self):
        return sum(self.scores)

    def next_call(self):
        self.call = self.ctx.rng.choice(["LEC", "TUPIES"])
        # the dial: a beginner gets 2.4 s to answer, a regular 1.2 s
        self.window = self.span = self.ctx.flow.pick(2.4, 1.2)
        self.wait = 0.6                    # a breath before the next call counts
        self.answered = [False] * self.n

    def update(self, dt, inp):
        self.left -= dt
        self.flash = (self.flash[0], self.flash[1] - dt)
        self.cheer = inp.crowd.cheer       # people watching, hands up: 0 with nobody there
        self.inps = inp.players
        for i, p in enumerate(inp.players):     # where each player's own figure stands
            p.stage(cx=160 if self.n == 1 else (110, 210)[i], floor_y=162, height=56)
        if self.left <= 0:
            return Result(self.score, detail={"moves": self.done},
                          scores=self.scores if self.n == 2 else None)
        if self.wait > 0:
            self.wait -= dt
            return None
        self.window -= dt
        for i, p in enumerate(inp.players):                 # the same code for one or two players
            did = p.fired("LEC") if self.call == "LEC" else p.down("TUPIES")
            if did and not self.answered[i]:
                self.answered[i] = True
                bonus = 2 if self.cheer > 0.5 else 1        # a cheering crowd doubles the points
                self.scores[i] += (10 + int(self.window * 5)) * bonus
                self.done += 1
                self.ctx.sound("hit")
        if all(self.answered):
            self.ctx.flow.hit()
            self.flash = (self.ctx.t("call.good"), 0.5)
            self.next_call()
        elif self.window <= 0:
            if any(self.answered):
                self.ctx.flow.hit(0.5)
            else:
                self.ctx.flow.miss()
                self.ctx.sound("miss")
                self.flash = (self.ctx.t("call.late"), 0.5)
            self.next_call()
        return None

    def draw(self, g):
        t = self.ctx.t
        g.lo.fill(g.pal.daugava)
        pygame.draw.rect(g.lo, g.pal.concrete, (0, 140, 320, 40))
        if self.n == 2:
            g.text(f"1: {self.scores[0]}", 4, 2, g.pal.amber)
            g.text(f"2: {self.scores[1]}", 4, 14, g.pal.lite(g.pal.tram))
        else:
            g.text(t("hud.score", n=self.score), 4, 2, g.pal.plaster)
        g.text(t("hud.time", s=max(0, int(self.left + 0.99))), 316, 2, g.pal.plaster, align="right")
        if self.ctx.record is not None:
            g.text(t("hud.record", n=self.ctx.record), 160, 2, g.pal.amber, align="center")
        if self.cheer > 0.5:
            g.text("X2", 160, 16, g.pal.verdigris, align="center")
        if self.wait <= 0:
            g.text(t("call." + self.call), 160, 60, g.pal.amber, scale=3, align="center",
                   shadow=g.pal.balsam)
            pygame.draw.rect(g.lo, g.pal.carmine, (100, 104, int(120 * max(0, self.window) / self.span), 4))
        if self.flash[1] > 0:
            g.text(self.flash[0], 160, 118, g.pal.verdigris, align="center")
        for p in self.inps:                     # the players see themselves in the game
            g.figure(p, outline=g.pal.balsam)

    def abort(self):
        return Result(self.score, detail={"moves": self.done, "left_early": True},
                      scores=self.scores if self.n == 2 else None)
