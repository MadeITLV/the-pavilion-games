"""Rīta rosme as an engine plug-in. rules.py holds the game; this file turns
the engine's moves into "what each player did this tick", feeds the rules and
draws the courtyard.

The players are in the picture as their own mirror figures (inp.stage,
g.figure). A small figure on the notice board shows every exercise, so nobody
has to read. While an exercise runs the game listens only for that one move
(inp.listen), so a jump cannot be taken for a kick."""
import math

import pygame
from rbg import Game, Result

from . import rules
from .rules import Round

W, H = 320, 180
FLOOR = 166
HEIGHT = 92
STAND = {1: (150,), 2: (104, 196)}
SKIN = (232, 190, 160)
FIRES = ("LEC", "SASIT", "SPER", "VICINI", "SKRIEN")      # moves that fire by themselves
EDGES = ("TUPIES", "AUGSA")                               # moves counted each time they turn on
LISTEN = {"SVERIES": "SVERIES", "STARKIS": "STARKIS", "MIERA": "MIERA"}

SOUND = {"rep": ("tick", 0.5), "norm": ("coin", 0.9), "froze": ("coin", 0.9), "moved": ("miss", 0.5)}


def demo_pose(key, beat):
    """The notice-board figure: where its hands, feet and hips are for an exercise.
    beat is 0 or 1. Units are pixels from the hips; y grows downward."""
    b = beat % 2
    p = {"dy": 0, "lean": 0, "lh": (-6, 2), "rh": (6, 2), "lf": (-3, 14), "rf": (3, 14), "lk": None, "rk": None}
    if key == "AUGSA":
        if b:
            p.update(lh=(-5, -18), rh=(5, -18))
    elif key == "SASIT":
        p.update(lh=(-9, -8), rh=(9, -8)) if not b else p.update(lh=(-1, -9), rh=(1, -9))
    elif key == "SVERIES":
        p["lean"] = -6 if not b else 6
        p.update(lh=(-7, 1), rh=(7, 1))
    elif key == "LEC":
        if b:
            p.update(dy=-6, lh=(-8, -12), rh=(8, -12), lf=(-4, 12), rf=(4, 12))
    elif key == "TUPIES":
        if b:
            p.update(dy=7, lh=(-9, -6), rh=(9, -6), lk=(-7, 3), rk=(7, 3), lf=(-4, 7), rf=(4, 7))
    elif key == "SKRIEN":
        if b:
            p.update(lk=(-4, 5), lf=(-2, 9), lh=(-6, -4), rh=(7, 3))
        else:
            p.update(rk=(4, 5), rf=(2, 9), rh=(6, -4), lh=(-7, 3))
    elif key == "SPER":
        if b:
            p.update(rf=(12, 6), lh=(-8, -2), rh=(4, 0))
    elif key == "VICINI":
        p.update(lh=(-11, -9), rh=(11, -9)) if not b else p.update(lh=(-10, 5), rh=(10, 5))
    elif key == "STARKIS":
        p.update(rk=(5, 5), rf=(1, 8), lh=(-9, -3), rh=(9, -3))
    elif key == "BRIVA":
        if b:
            p.update(lh=(-6, -17), rh=(8, -12), rf=(10, 8))
        else:
            p.update(dy=-4, lh=(-9, -10), rh=(6, -17))
    return p


class RitaRosme(Game):
    def start(self, ctx):
        self.ctx = ctx
        self.n = len(ctx.players)
        flow = getattr(ctx, "flow", None) if self.n == 1 else None
        self.round = Round(rng=ctx.rng, flow=flow, players=self.n)
        self.fx = ctx.fx
        self.inps = []
        self.was = [dict() for _ in range(self.n)]      # which edge moves were on last tick
        self.clock = 0.0
        self.watchers = 0
        self.line = (ctx.t("radio.ready"), 9.0)         # what the radio is saying
        self.pulse = [0.0] * self.n                     # > 0 just after a rep, for the counter
        self.held_beats = 0                             # ticks heard during a freeze
        self.reps = [0] * self.n                        # repetitions in this exercise, for the climbing note
        self.scold = 0.0                                # > 0 while the radio rattles over a remark
        self.party = 0.0                                # > 0 while the whole house cheers a new programme
        self.heads = [(x, y, (x * 3 + y) % 7) for y in (40, 78) for x in range(14, W - 60, 38)]

    def format_score(self, n):
        return str(n)

    # ------------------------------------------------------------ update
    def _did(self, i, p, key):
        """What this player did this tick, as the rules want it."""
        if not p.present:
            return {}
        fired = {name for name in FIRES if p.fired(name)}
        for name in EDGES:
            on = bool(p.down(name))
            if on and not self.was[i].get(name):
                fired.add(name)
            self.was[i][name] = on
        return {"fired": fired, "lean": p.value("SVERIES"), "one_leg": p.level("STARKIS"),
                "still": p.level("MIERA")}

    def update(self, dt, inp):
        r, t, pal, fx = self.round, self.ctx.t, self.ctx.pal, self.fx
        self.clock += dt
        self.inps = list(inp.players[:self.n])
        only = r.key if r.phase in ("CALL", "WORK") and r.key in rules.EXERCISES else None
        if r.phase == "FREEZE":
            only = "MIERA"                              # the radio crackled: nothing but standing still
        did = []
        for i, p in enumerate(self.inps):
            p.stage(cx=STAND[self.n][i], floor_y=FLOOR, height=HEIGHT)
            if only:
                p.listen(LISTEN.get(only, only))        # only the exercise the radio called can fire
            else:
                p.listen()
            did.append(self._did(i, p, r.key))
        crowd = getattr(inp, "crowd", None)
        self.watchers = crowd.count if crowd else 0
        yard = crowd.energy if crowd and crowd.count else 0.0
        r.update(dt, did, yard)

        heard = set()
        for kind, i, info in r.events:
            if kind not in heard:
                heard.add(kind)
                self.ctx.sound(*SOUND[kind])
            tint = pal.lite(pal.tram) if i else pal.amber
            x = STAND[self.n][i]
            if kind == "rep":
                self.pulse[i] = 0.25
                fx.bump(f"reps{i}")
                fx.pop(f"+{info['points']}", x + 26, FLOOR - HEIGHT - 6, tint, 1.0, rise=16)
                self.reps[i] += 1                        # each repetition one step up the scale,
                self.ctx.combo_sound(self.reps[i], 0.45)  # so a set climbs like a count
                fx.dust(x, FLOOR, 4, width=24)
                fx.bump("score")
            elif kind == "froze":
                fx.big(x, FLOOR - HEIGHT - 14, t("radio.froze", n=info["points"]), tint)
                fx.ring(x + 34, FLOOR - HEIGHT, 6, 30, pal.verdigris, 0.4)
                self.ctx.sound("chime", 0.6)
            elif kind == "moved":
                fx.bad(x, FLOOR - HEIGHT - 6, t("radio.moved"))
            elif kind == "norm":
                fx.big(x, FLOOR - HEIGHT - 14, t("radio.good"), tint)
                self.ctx.sound("clap", 0.6)
        for key, fields in r.messages:
            if key == "call":
                self.line = (t("radio.next"), rules.CALL)
                self.ctx.sound("bell", 0.7)
                self.reps = [0] * len(self.reps)         # a new exercise starts its scale again
            elif key == "freeze":
                self.line = (t("radio.freeze"), rules.FREEZE_S)
                self.ctx.music_stop(80)
                self.ctx.sound("static", 0.9)                  # the radio crackles and the music is gone
                self.ctx.sound("whoosh", 0.5)
                self.held_beats = 0
                fx.flash(pal.plaster, 0.2, 90)
                fx.banner(t("radio.stop"), pal.carmine, 2.0, rules.FREEZE_S - 0.3, y=60)
            elif key == "go":
                self.line = ("", 0.0)
                self.ctx.sound("go", 0.8)
                if fields.get("again"):
                    self.ctx.music()
            elif key == "free":
                self.line = (t("radio.free"), rules.FREE)
                self.ctx.sound("power", 0.8)
                fx.banner(t("ex.BRIVA"), pal.amber, 2.0, 1.4, y=60)
                self.ctx.music(hurry=True)
            elif key == "remark":                      # a box of the remarks counter gets its red cross
                fx.banner(t("radio.remark"), pal.carmine, 2.0, 1.6, y=74)
                self.ctx.sound("miss", 0.8)
                self.ctx.sound("static", 0.35)
                fx.shake(0.25)
                fx.flash(pal.carmine, 0.15, 60)
                fx.bump("remark")
                if self.n == 1:
                    bx, by = self._remark_box(fields["n"] - 1)
                    fx.ring(bx + 3.5, by + 3.5, 2, 16, pal.carmine, 0.4, 2)
                    fx.burst(bx + 3.5, by + 3.5, pal.carmine, 10, 60)
                self.scold = 0.9
            elif key == "round":                       # a programme got through: the whole house cheers
                fx.banner(t("radio.round", n=fields["n"]), pal.amber, 3.0, 2.4, y=56)
                fx.pop(t("radio.round_sub"), W / 2, 92, pal.plaster, 1.5, life=2.4, rise=4)
                fx.flash(pal.plaster, 0.2, 90)
                fx.shake(0.15)
                fx.confetti()
                self.ctx.sound("fanfare", 0.8)
                self.ctx.sound("cheer", 0.6)
                self.party = 3.0
                self.ctx.music()
            elif key == "end":
                self.line = (t("radio.end"), 9.0)
                self.ctx.sound("lose")
        if r.phase == "FREEZE" and r.t >= rules.FREEZE_GRACE:     # held breath: a soft tick each half second, rising
            beats = int((r.t - rules.FREEZE_GRACE) / 0.5) + 1
            if beats > self.held_beats:
                self.held_beats = beats
                self.ctx.sound("tick", 0.6, pitch=min(12, beats * 2))
        self.line = (self.line[0], self.line[1] - dt)
        self.pulse = [max(0.0, v - dt) for v in self.pulse]
        self.scold = max(0.0, self.scold - dt)
        self.party = max(0.0, self.party - dt)
        if r.done:
            for p in self.inps:
                p.listen()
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
        self._yard(g)
        self._board(g)
        for p in self.inps:
            g.figure(p, style="dressed")
        self._hud(g)

    def _yard(self, g):
        lo, pal, r = g.lo, g.pal, self.round
        lo.fill(pal.lite(pal.tram, 0.6))                                   # early sky
        lively = r.yard
        for n, (x, y, k) in enumerate(self.heads):                         # behind the windows' open glass
            up = lively > 0.15 + (k / 7.0) * 0.7 or self.party > 0         # this neighbour has joined in
            pygame.draw.rect(lo, pal.amber if up or k == 0 else pal.daugava, (x, y, 22, 20))
            if up:
                still = r.phase == "FREEZE"                                # they freeze too when the radio crackles
                bob = 0 if still else int(math.sin(self.clock * 9 + n) * 2)
                shirt = (pal.carmine, pal.verdigris, pal.tram, pal.brick)[n % 4]
                pygame.draw.rect(lo, shirt, (x + 5, y + 12 + bob, 9, 8 - bob))
                pygame.draw.rect(lo, SKIN, (x + 7, y + 7 + bob, 5, 5))
                arm = y + 3 + bob if (n % 2 if still else int(self.clock * 4 + n) % 2) else y + 12 + bob
                pygame.draw.rect(lo, shirt, (x + 3, arm, 2, 8))
                pygame.draw.rect(lo, shirt, (x + 14, arm, 2, 8))
        lo.blit(self.ctx.image("fasade.png"), (0, 26))                    # the photographed panel house
        # the radio on its sill, bottom left window
        rx, ry = 20, 112
        pygame.draw.rect(lo, pal.plaster, (rx - 6, ry + 25, 50, 3))
        beat = int(self.clock * 4) % 2 if r.phase != "FREEZE" else 0     # the radio stops bouncing when it crackles
        if r.phase == "FREEZE" or self.scold > 0:
            rx += (1, -1, 0, 1, 0)[int(self.clock * 30) % 5]                # and rattles with static, or a telling-off
        elif self.party > 0:
            beat = int(self.clock * 8) % 2 * 3                             # and bounces for a new programme
        g.sprite(self.ctx.image("radio.png"), rx + 19, ry + 25.5 - beat, h=16, anchor="midbottom")
        if r.phase == "FREEZE":                                            # static: speckles on the speaker, zigzags
            k, s = int(self.clock * 20), g.scale
            for i in range(6):
                px, py = rx + 9 + (k * 7 + i * 3) % 9, ry + 15 + (k * 3 + i * 5) % 7
                g.hd.fill(pal.plaster, (px * s, py * s, s, s))
            for i in range(2):
                f = (self.clock * 2.5 + i * 0.5) % 1.0
                zx, zy = rx + 40 + f * 18, ry + 2 - f * 10
                pygame.draw.lines(lo, pal.plaster, False, [(zx, zy), (zx + 3, zy - 3), (zx + 1, zy - 5), (zx + 4, zy - 8)], 1)
        if r.phase not in ("READY", "END", "FREEZE"):
            for i in range(2):                                             # notes drifting off
                f = (self.clock * 0.7 + i * 0.5) % 1.0
                nx, ny = rx + 40 + f * 22, ry + 4 - f * 18 + math.sin(f * 9) * 3
                pygame.draw.rect(lo, pal.balsam, (nx, ny, 3, 2))
                pygame.draw.rect(lo, pal.balsam, (nx + 2, ny - 5, 1, 6))
        lo.blit(self.ctx.image("pagalms.png"), (0, 138))                  # the courtyard: grass, the paved strip

    def _board(self, g):
        """The notice board on the right: a small figure doing the exercise."""
        lo, pal, r = g.lo, g.pal, self.round
        bx, by, bw, bh = 262, 82, 50, 62
        pygame.draw.rect(lo, pal.dark(pal.brick, 0.5), (bx + 6, by + bh, 3, 22))
        pygame.draw.rect(lo, pal.dark(pal.brick, 0.5), (bx + bw - 9, by + bh, 3, 22))
        pygame.draw.rect(lo, pal.balsam, (bx - 1, by - 1, bw + 2, bh + 2))
        pygame.draw.rect(lo, pal.plaster, (bx, by, bw, bh))
        pygame.draw.rect(lo, pal.carmine, (bx, by, bw, 11))
        g.text(self.ctx.t("board"), bx + bw / 2, by + 1, pal.plaster, align="center")
        key = r.key if r.phase in ("CALL", "WORK", "FREE") else "MIERA"
        speed = 5.0 if key in ("SKRIEN", "SASIT", "BRIVA") else 2.4
        p = demo_pose(key, int(self.clock * speed))
        hx, hy = bx + bw / 2 + p["lean"] * 0.5, by + 38 + p["dy"]          # hips
        sx, sy = hx + p["lean"], hy - 14                                   # shoulders
        ink = pal.balsam
        for foot, knee in ((p["lf"], p["lk"]), (p["rf"], p["rk"])):
            end = (bx + bw / 2 + foot[0], by + 38 + foot[1])
            if knee:
                mid = (hx + knee[0], hy + knee[1])
                pygame.draw.line(lo, ink, (hx, hy), mid, 3)
                pygame.draw.line(lo, ink, mid, end, 3)
            else:
                pygame.draw.line(lo, ink, (hx, hy), end, 3)
        pygame.draw.line(lo, pal.carmine, (hx, hy), (sx, sy), 5)
        for hand in (p["lh"], p["rh"]):
            pygame.draw.line(lo, pal.carmine, (sx, sy + 1), (sx + hand[0], sy + 12 + hand[1]), 2)
            pygame.draw.rect(lo, SKIN, (sx + hand[0] - 1, sy + 11 + hand[1], 3, 3))
        pygame.draw.circle(lo, SKIN, (int(sx + p["lean"] * 0.3), int(sy - 5)), 4)

    @staticmethod
    def _remark_box(i):
        """Top left corner of the i-th remark box, on the left under the exercise name."""
        return 57 + i * 10, 54

    def _remarks(self, g):
        """PIEZĪMES and three boxes: a red cross in each remark, the newest one punching
        in, and the last empty box blinking once a second remark has been given."""
        r, pal, lo = self.round, g.pal, g.lo
        g.text(self.ctx.t("hud.remarks"), 4, 52, pal.plaster if r.remarks < 2 else pal.carmine, shadow=pal.balsam,
               layer="hd", plate=pal.balsam)
        pygame.draw.rect(lo, pal.balsam, (54, 53, 10 * rules.REMARKS + 3, 10))
        for i in range(rules.REMARKS):
            x, y = self._remark_box(i)
            if i < r.remarks:
                grow = round((self.fx.bump_scale("remark", 1.0, 0.8) - 1) * 4) if i == r.remarks - 1 else 0
                pygame.draw.rect(lo, pal.carmine, (x - grow, y - grow, 8 + 2 * grow, 8 + 2 * grow))
                pygame.draw.line(lo, pal.plaster, (x + 1, y + 1), (x + 6, y + 6), 1)
                pygame.draw.line(lo, pal.plaster, (x + 6, y + 1), (x + 1, y + 6), 1)
            else:
                warn = r.remarks == rules.REMARKS - 1 and int(self.clock * 3) % 2 == 0
                pygame.draw.rect(lo, pal.carmine if warn else pal.concrete, (x, y, 8, 8), 1)

    def _hud(self, g):
        r, pal, t = self.round, g.pal, self.ctx.t
        shadow = pal.balsam
        if self.n == 2:
            g.text(f"1: {r.scores[0]}", 4, 2, pal.amber, shadow=shadow, layer="hd", plate=shadow)
            g.text(f"2: {r.scores[1]}", W - 4, 2, pal.lite(pal.tram), align="right", shadow=shadow, layer="hd",
                   plate=shadow)
        else:
            g.text(t("hud.score", n=r.score), 4, 2, pal.plaster, shadow=shadow, layer="hd", plate=shadow)
            if r.phase not in ("READY", "END"):
                self._remarks(g)
            if self.ctx.record:
                g.text(t("hud.record", n=self.ctx.record), W - 4, 2, pal.amber, align="right", shadow=shadow,
                       layer="hd", plate=shadow)
        if r.yard > 0.08:
            g.text(t("hud.yard", m=f"{r.mult:.1f}"), W / 2, 2, pal.verdigris, align="center", shadow=shadow,
                   layer="hd")
        if r.phase == "FREEZE" and r.t >= rules.FREEZE_GRACE:          # a ring closing beside each player's head
            f = min(1.0, (r.t - rules.FREEZE_GRACE) / (rules.FREEZE_S - rules.FREEZE_GRACE))
            for i in range(self.n):
                cx, cy = STAND[self.n][i] + 34, FLOOR - HEIGHT
                ok = r.frozen[i]
                col = pal.verdigris if ok else pal.carmine
                rect = pygame.Rect(cx - 9, cy - 9, 18, 18)
                pygame.draw.circle(g.lo, pal.balsam, (cx, cy), 10, 3)
                if ok:
                    pygame.draw.arc(g.lo, col, rect, math.pi / 2, math.pi / 2 + f * math.tau, 2)
                else:
                    pygame.draw.line(g.lo, col, (cx - 5, cy - 5), (cx + 5, cy + 5), 2)
                    pygame.draw.line(g.lo, col, (cx + 5, cy - 5), (cx - 5, cy + 5), 2)
        if r.phase in ("CALL", "WORK", "FREEZE"):
            calling = r.phase == "CALL"
            name = t("ex." + r.key) if r.phase != "FREEZE" else ""
            wide = g.text_width(name, 2) > W - 12
            g.text(name, W / 2, 13, pal.amber if calling else pal.plaster, scale=1 if wide else 2, align="center",
                   shadow=shadow, layer="hd")
            if not calling:                                              # time left, and each player's count
                f = r.left / rules.WORK
                pygame.draw.rect(g.lo, pal.balsam, (59, 171, 202, 6))
                pygame.draw.rect(g.lo, pal.amber, (60, 172, int(200 * f), 4))
                hold = rules.EXERCISES[r.key][0] == "hold"
                for i in range(self.n):
                    tint = pal.lite(pal.tram) if i else pal.amber
                    made = r.made[i]
                    text = f"{int(r.reps[i])}/{r.norm}" + (" S" if hold else "")
                    g.text(text, STAND[self.n][i] - (52 if self.n == 1 else 34), FLOOR - HEIGHT - 8, pal.verdigris if made else tint,
                           scale=self.fx.bump_scale(f"reps{i}", 2.0, 0.35), align="center", shadow=shadow,
                           layer="hd")
        elif r.phase == "FREE":
            g.text(str(max(1, math.ceil(r.left))), W / 2, 13, pal.amber, scale=2, align="center", shadow=shadow,
                   layer="hd")
        if self.line[1] > 0 and self.line[0]:
            end = r.phase == "END"
            g.text(self.line[0], W / 2, 44 if end else 39, pal.amber if end else pal.plaster,
                   scale=2 if end and g.text_width(self.line[0], 2) < W - 8 else 1, align="center",
                   shadow=shadow, layer="hd")
        if self.watchers and r.yard < 0.3 and r.phase == "WORK" and int(self.clock * 2) % 4:
            g.text(t("crowd.hint"), W / 2, 158, pal.plaster, align="center", shadow=shadow, layer="hd")
