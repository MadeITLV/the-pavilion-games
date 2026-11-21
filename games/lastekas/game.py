"""Lāstekas as an engine plug-in. rules.py holds the game; this file puts the
player's own body under the eaves, feeds its joints to the rules and draws
the street.

The figure on the screen is the engine's mirror of the player (inp.stage,
inp.mirror, g.figure), so what the rules test is exactly what is drawn."""
import math

import pygame
from rbg import Game, Result

from . import rules
from .rules import Round

W, H = rules.W, rules.H
EAVE, FLOOR = rules.EAVE, rules.FLOOR
HEIGHT = 96                         # screen units a standing player is tall
STAND = {1: (160,), 2: (110, 210)}  # where each player's figure stands
SKIN = (232, 190, 160)
ICE = (176, 214, 236)
ICE_LIGHT = (232, 244, 250)
ICE_DARK = (112, 160, 200)
GOLD = (244, 208, 96)
SNOW = (240, 244, 248)

SOUND = {"snap": ("crunch", 0.7), "smash": ("chop", 0.9), "hit": ("hurt", 1.0), "buried": ("thud", 1.0),
         "land": ("tick", 0.35), "shake": ("tick", 0.2), "snow_warn": ("whoosh", 0.7),
         "snow_land": ("thud", 0.7), "thaw": ("power", 0.8), "sun": ("chime", 0.8), "near": ("blip", 0.4)}


class Lastekas(Game):
    def start(self, ctx):
        self.ctx = ctx
        self.n = len(ctx.players)                      # 1, or 2 side by side under the same roof
        flow = getattr(ctx, "flow", None) if self.n == 1 else None
        self.round = Round(rng=ctx.rng, flow=flow, players=self.n)
        self.fx = ctx.fx
        self.inps = []
        self.clock = 0.0
        self.watchers = 0
        self.note = ("", 0.0, ctx.pal.plaster)         # the big line across the middle
        self.care_x = 30.0                             # where the caretaker is on the roof
        self.hats = []                                 # [x, y, vx, vy, spin]: hats knocked off
        self.drips = []                                # [x, y, vy]: water off the tips
        self.windows = [(x, y, (x * 7 + y * 3) % 5 == 0) for y in (62, 104) for x in range(22, W - 20, 46)]

    def format_score(self, n):
        return str(n)

    # ------------------------------------------------------------ update
    def update(self, dt, inp):
        r, t, pal, fx = self.round, self.ctx.t, self.ctx.pal, self.fx
        self.clock += dt
        self.inps = list(inp.players[:self.n])
        for i, p in enumerate(self.inps):
            p.stage(cx=STAND[self.n][i], floor_y=FLOOR, height=HEIGHT)
        bodies = [p.mirror() for p in self.inps]
        crowd = getattr(inp, "crowd", None)            # people behind the player can bring the sun out
        self.watchers = crowd.count if crowd else 0
        if crowd and (crowd.cheered or crowd.jumps):
            r.cheer()
        r.update(dt, bodies)

        heard = set()
        for kind, x, y, info in r.events:
            if kind in SOUND and kind not in heard:
                heard.add(kind)
                self.ctx.sound(*SOUND[kind])
            who = info.get("player", 0)
            tint = pal.lite(pal.tram) if who else pal.amber
            if kind == "snap":
                fx.good(x, y, f"+{info['points']}", tint)
                fx.shards(x, y, ICE, n=6)
                self.ctx.sound("tink", 0.6)
                self.ctx.combo_sound(info["streak"], 0.6)     # a clean run climbs the scale
                if info["streak"] % rules.STREAK_N == 0 and info["mult"] > 1:
                    fx.pop(f"X{info['mult']}", x, y - 16, pal.plaster, 1.6)
                    self.ctx.sound("coin", 0.7)
            elif kind == "smash":
                fx.big(x, y, t("say.smash", n=info["points"]), tint)
                self.ctx.combo_sound(info.get("streak", 1), 0.7)
                fx.shards(x, y, ICE_LIGHT, n=12, speed=130)
            elif kind in ("hit", "buried"):
                fx.bad(x, y, t("say.ouch" if kind == "hit" else "say.buried"))
                fx.shards(x, y, ICE if kind == "hit" else SNOW, n=10)
                side = -1 if x < W / 2 else 1
                self.hats.append([x, y - 6, side * 50.0, -150.0, 0.0])
            elif kind == "land":
                fx.shards(x, FLOOR - 2, ICE, n=4, speed=50)
            elif kind == "near":
                fx.pop(t("say.near", n=info["points"]), x, y, pal.plaster, 1.0, rise=14)
            elif kind == "snow_land":
                fx.burst(x, FLOOR - 4, SNOW, n=30, speed=90, life=0.7, size=2)
                fx.shake(0.25)
        for key, fields in r.messages:
            if key == "thaw":                          # the last seconds: everything lets go
                fx.flash(pal.amber, 0.25, 70)
                fx.shake(0.2)
                self.ctx.music(hurry=True)
            if key in ("go", "thaw", "snow", "sun"):
                col = {"go": pal.amber, "thaw": pal.amber, "snow": pal.carmine, "sun": pal.amber}[key]
                self.note = (t("say." + key), 2.2 if key != "go" else 1.2, col)
            elif key == "spring":
                self.note = (t("say.spring"), 9.0, pal.amber)
                fx.confetti()
                self.ctx.sound("fanfare")
            elif key == "lost":
                self.note = (t("say.lost"), 9.0, pal.carmine)
                self.ctx.sound("lose")
            elif key == "bonus":
                fx.pop(t("say.bonus", n=fields["n"]), STAND[self.n][fields["player"]], 96, pal.amber, 1.0, life=2.5)
        self.note = (self.note[0], self.note[1] - dt, self.note[2])

        snow = r.snow
        want = snow["x"] + rules.SNOW_W / 2 if snow and snow["state"] == "warn" else 30 + math.sin(self.clock * 0.4) * 12
        self.care_x += (want - self.care_x) * min(1.0, dt * 6)
        for h in self.hats:
            h[3] += 420 * dt
            h[0] += h[2] * dt
            h[1] += h[3] * dt
            h[4] += 500 * dt
        self.hats = [h for h in self.hats if h[1] < H + 10]
        for c in r.icicles:                            # a drop off the tip now and then while it grows
            if c.state == "grow" and c.len > 8 and int((self.clock + c.x) * 60) % 70 == 0:
                self.drips.append([c.x, c.tip, 0.0])
        for d in self.drips:
            d[2] += 300 * dt
            d[1] += d[2] * dt
        self.drips = [d for d in self.drips if d[1] < FLOOR]

        if r.done:
            return self._result()
        return None

    def _result(self, **more):
        res = self.round.result()
        return Result(res["score"], detail=dict(res["details"], **more),
                      title=self.ctx.t("rank." + res["rank"]),
                      scores=res["by"] if self.n == 2 else None)

    def abort(self):
        return self._result(left_early=True)

    # ------------------------------------------------------------ drawing
    def draw(self, g):
        r = self.round
        self._street(g)
        self._snow(g)
        for i, p in enumerate(self.inps):
            hurt = r.hurt[i] > 0 and int(self.clock * 14) % 2 == 0
            g.figure(p, outline=g.pal.balsam, alpha=70 if not r.alive(i) else 120 if hurt else 255)
            self._hat(g, i, p)
        self._icicles(g)
        self._hud(g)

    def _street(self, g):
        lo, pal = g.lo, g.pal
        sunny = self.round.sun > 0 or (self.round.phase == "END" and self.round.won)
        wall = pal.lite(pal.amber, 0.55) if sunny else pal.dark(pal.plaster, 0.12)
        lo.fill(wall)
        for x in range(0, W, 46):                                        # pilasters
            pygame.draw.rect(lo, pal.dark(wall, 0.08), (x, EAVE, 6, FLOOR - EAVE))
        for x, y, lit in self.windows:
            pygame.draw.rect(lo, pal.dark(pal.concrete, 0.35), (x - 1, y - 1, 24, 32))
            pygame.draw.rect(lo, pal.amber if lit else pal.daugava, (x, y, 22, 30))
            pygame.draw.rect(lo, pal.plaster, (x + 10, y, 2, 30))
            pygame.draw.rect(lo, pal.plaster, (x, y + 12, 22, 2))
            pygame.draw.rect(lo, SNOW, (x - 2, y + 30, 26, 2))             # snow on the sill
        pygame.draw.rect(lo, pal.daugava if not sunny else pal.lite(pal.tram, 0.3), (0, 0, W, EAVE - 14))   # sky
        self._caretaker(g)                                                 # he stands behind the roof edge
        pygame.draw.rect(lo, pal.dark(pal.brick, 0.35), (0, EAVE - 14, W, 8))                              # roof edge
        pygame.draw.rect(lo, SNOW, (0, EAVE - 18, W, 5))
        for x in range(0, W, 9):
            pygame.draw.rect(lo, SNOW, (x, EAVE - 20 + (x * 7) % 3, 6, 3))
        pygame.draw.rect(lo, pal.dark(pal.concrete, 0.3), (0, EAVE - 6, W, 6))                             # gutter
        pygame.draw.rect(lo, pal.concrete, (0, FLOOR - 4, W, H - FLOOR + 4))                               # pavement
        pygame.draw.rect(lo, SNOW, (0, FLOOR - 6, W, 3))
        for x in range(4, W, 23):
            pygame.draw.rect(lo, pal.dark(pal.concrete, 0.15), (x, FLOOR + 3 + (x % 3) * 3, 9, 1))
        # the tape nobody reads
        for x in range(0, W, 16):
            pygame.draw.rect(lo, pal.carmine if (x // 16) % 2 == 0 else pal.plaster, (x, H - 10, 16, 10))
        tw = g.text_width(self.ctx.t("tape"))
        pygame.draw.rect(lo, pal.plaster, (W / 2 - tw / 2 - 4, H - 10, tw + 8, 10))
        g.text(self.ctx.t("tape"), W / 2, H - 10, pal.carmine, align="center")

    @staticmethod
    def _person(lo, x, floor, shirt, legs, hat=None, arm_up=False):
        """A small figure made of blocks. x is the middle of the feet. Returns the top of the head."""
        x, floor = int(x), int(floor)
        pygame.draw.rect(lo, legs, (x - 4, floor - 8, 3, 8))
        pygame.draw.rect(lo, legs, (x + 1, floor - 8, 3, 8))
        pygame.draw.rect(lo, shirt, (x - 5, floor - 19, 10, 11))
        pygame.draw.rect(lo, shirt, (x + 5, floor - (26 if arm_up else 18), 3, 9))
        pygame.draw.rect(lo, SKIN, (x - 3, floor - 25, 6, 6))
        if hat:
            pygame.draw.rect(lo, hat, (x - 4, floor - 27, 8, 3))
        return floor - 27

    def _caretaker(self, g):
        """The caretaker on the roof. He walks to where the snow will go and shovels."""
        r, lo, pal = self.round, g.lo, g.pal
        s = r.snow
        x = self.care_x
        swing = bool(s and s["state"] == "warn" and int(self.clock * 6) % 2 == 0)
        self._person(lo, x, EAVE - 5, pal.brick, pal.balsam, hat=pal.dark(pal.verdigris, 0.4), arm_up=swing)
        pygame.draw.line(lo, pal.dark(pal.brick, 0.5), (x + 7, EAVE - 30 if swing else EAVE - 22),
                         (x + 13, EAVE - 16), 1)                           # the shovel
        pygame.draw.rect(lo, pal.concrete, (x + 11, EAVE - 18, 6, 3))

    def _snow(self, g):
        r, lo, pal = self.round, g.lo, g.pal
        s = r.snow
        if not s:
            return
        x, w = s["x"], rules.SNOW_W
        if s["state"] == "warn":
            f = s["t"] / rules.SNOW_WARN
            blink = int(self.clock * (6 + 10 * f)) % 2 == 0
            shade = pygame.Surface((w, 8), pygame.SRCALPHA)
            pygame.draw.ellipse(shade, (*pal.balsam, 90 + int(110 * f)), (0, 0, w, 8))
            lo.blit(shade, (x, FLOOR - 4))
            if blink:                                                     # arrows down, where it will land
                for ax in (x + 10, x + w / 2, x + w - 10):
                    pygame.draw.polygon(lo, pal.carmine, [(ax - 4, EAVE + 4), (ax + 4, EAVE + 4), (ax, EAVE + 11)])
            if f > 0.75:                                                  # the heap on its way down
                y = EAVE + (FLOOR - EAVE - 16) * ((f - 0.75) / 0.25) ** 2
                pygame.draw.ellipse(lo, SNOW, (x + 4, y - 14, w - 8, 22))
                pygame.draw.ellipse(lo, pal.lite(pal.tram, 0.75), (x + 10, y - 2, w - 24, 8))
        else:
            f = min(1.0, s["t"] / rules.SNOW_LIE)
            h = int(16 * (1 - f * 0.6))
            pygame.draw.ellipse(lo, SNOW, (x, FLOOR - h, w, h * 2))
            pygame.draw.rect(lo, pal.concrete, (x, FLOOR, w, h + 2))
            pygame.draw.rect(lo, SNOW, (x, FLOOR - 2, w, 3))

    def _icicles(self, g):
        """Icicles go on the hd layer, in front of the player's figure."""
        r, k, hd = self.round, g.scale, g.hd
        gold = r.sun > 0
        for c in r.icicles:
            wob = math.sin(self.clock * 46 + c.x) * 1.4 if c.state == "shake" else 0.0
            x, top = c.x + wob, EAVE + c.y
            half = 2.0 + c.len * 0.11
            body = GOLD if gold else ICE
            pts = [((x - half) * k, top * k), ((x + half) * k, top * k), (x * k, (top + c.len) * k)]
            pygame.draw.polygon(hd, ICE_DARK, [((x - half - 0.6) * k, top * k), ((x + half + 0.6) * k, top * k),
                                               (x * k, (top + c.len + 1.2) * k)])
            pygame.draw.polygon(hd, body, pts)
            pygame.draw.polygon(hd, ICE_LIGHT, [((x - half * 0.5) * k, top * k), ((x - half * 0.05) * k, top * k),
                                                ((x - half * 0.12) * k, (top + c.len * 0.6) * k)])
            if c.state == "shake" and int(self.clock * 12) % 2 == 0:
                g.text("!", x, top + c.len + 2, g.pal.carmine, align="center", shadow=g.pal.plaster, layer="hd")
        for x, y, _ in self.drips:
            pygame.draw.rect(hd, ICE_LIGHT, pygame.Rect(x * k - 1, y * k, 2, 4))

    def _hat(self, g, i, p):
        """The hats a player has left sit on the head, stacked. A hit knocks the top one off."""
        r, pal, k = self.round, g.pal, g.scale
        nose = p.mirror().get("nose")
        if not nose:
            return
        tint = pal.lite(pal.tram) if i else pal.amber
        for n in range(r.lives[i]):
            y = nose[1] - 9 - n * 5
            pygame.draw.rect(g.hd, pal.balsam, pygame.Rect((nose[0] - 8) * k, (y - 1) * k, 16 * k, 6 * k))
            pygame.draw.rect(g.hd, pal.dark(pal.brick, 0.2) if n % 2 == 0 else pal.dark(pal.verdigris, 0.3),
                             pygame.Rect((nose[0] - 7) * k, y * k, 14 * k, 4 * k))
            pygame.draw.rect(g.hd, tint, pygame.Rect((nose[0] - 7) * k, (y + 3) * k, 14 * k, 1 * k))

    def _hud(self, g):
        r, pal, t, k = self.round, g.pal, self.ctx.t, g.scale
        for x, y, _, _, spin in self.hats:                               # hats in flight
            img = pygame.Surface((14 * k, 5 * k), pygame.SRCALPHA)
            img.fill(pal.dark(pal.brick, 0.2))
            img = pygame.transform.rotate(img, spin)
            g.hd.blit(img, img.get_rect(center=(x * k, y * k)))
        ink, shadow = pal.plaster, pal.balsam
        if self.n == 2:
            g.text(f"1: {r.scores[0]}", 4, 2, pal.amber, shadow=shadow, layer="hd")
            g.text(f"2: {r.scores[1]}", W - 4, 2, pal.lite(pal.tram), align="right", shadow=shadow, layer="hd")
        else:
            g.text(t("hud.score", n=r.score), 4, 2, ink, shadow=shadow, layer="hd",
                   scale=self.fx.bump_scale("score"))
            if self.ctx.record:
                g.text(t("hud.record", n=self.ctx.record), W - 4, 2, pal.amber, align="right", shadow=shadow,
                       layer="hd")
        if r.phase == "PLAY":
            low = r.left <= rules.THAW
            g.text(t("hud.time", s=int(math.ceil(r.left))), W / 2, 2, pal.amber if low else ink, align="center",
                   shadow=shadow, layer="hd")
            for i in range(self.n):                                      # the streak multiplier by the player
                m = r.mult(i)
                if m > 1 and r.alive(i):
                    g.text(f"X{m}", STAND[self.n][i], FLOOR - 4, pal.amber, align="center", shadow=shadow,
                           layer="hd")
        if r.phase == "READY":
            g.text(t("hud.ready"), W / 2, 66, pal.amber, align="center", shadow=shadow, layer="hd")
            g.text(t("hud.how1"), W / 2, 84, ink, align="center", shadow=shadow, layer="hd")
            g.text(t("hud.how2"), W / 2, 96, ink, align="center", shadow=shadow, layer="hd")
        if self.note[1] > 0:
            end = r.phase == "END"
            g.text(self.note[0], W / 2, 60 if end else 44, self.note[2], scale=2 if end else 1, align="center",
                   shadow=shadow, layer="hd")
        if self.watchers and r.cheer_ready and int(self.clock * 2) % 4:
            g.text(t("crowd.hint"), W / 2, FLOOR - 16, ink, align="center", shadow=shadow, layer="hd")
