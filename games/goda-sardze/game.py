"""Goda sardze as an engine plug-in. rules.py holds the game; this file reads
the body, feeds the rules and draws the square in front of the monument.

The guard on the screen is the player's own body, joint for joint, so the
picture answers every move at once. The pose to take is drawn behind it."""
import math

import pygame
from rbg import Game, Result

from . import rules
from .rules import Round

W, H = 320, 180
FLOOR = 160                 # lo y of the guard's feet
CX = 160                    # lo x of the post
S = 86.0                    # lo units per body height
SKIN = (232, 190, 160)

BONES = (("l_hip", "l_knee"), ("l_knee", "l_ankle"), ("r_hip", "r_knee"), ("r_knee", "r_ankle"),
         ("l_shoulder", "l_elbow"), ("l_elbow", "l_wrist"), ("r_shoulder", "r_elbow"), ("r_elbow", "r_wrist"))
NEED = ("nose", "l_shoulder", "r_shoulder", "l_hip", "r_hip", "l_knee", "r_knee", "l_ankle", "r_ankle",
        "l_elbow", "r_elbow", "l_wrist", "r_wrist")


def _stand():
    """A body standing to attention, in body heights: x toward the player's right, y up from the floor."""
    return {"nose": (0, 0.92), "l_shoulder": (-0.11, 0.80), "r_shoulder": (0.11, 0.80),
            "l_elbow": (-0.14, 0.63), "r_elbow": (0.14, 0.63), "l_wrist": (-0.14, 0.47), "r_wrist": (0.14, 0.47),
            "l_hip": (-0.07, 0.50), "r_hip": (0.07, 0.50), "l_knee": (-0.07, 0.26), "r_knee": (0.07, 0.26),
            "l_ankle": (-0.07, 0.0), "r_ankle": (0.07, 0.0)}


def _lean(p, deg):
    a = math.radians(deg)
    out = dict(p)
    for n in ("nose", "l_shoulder", "r_shoulder", "l_elbow", "r_elbow", "l_wrist", "r_wrist"):
        x, y = p[n][0], p[n][1] - 0.50
        out[n] = (x * math.cos(a) + y * math.sin(a), 0.50 - x * math.sin(a) + y * math.cos(a))
    return out


def _shapes():
    base = _stand()
    up = dict(base, l_elbow=(-0.17, 0.96), r_elbow=(0.17, 0.96), l_wrist=(-0.13, 1.13), r_wrist=(0.13, 1.13))
    out = dict(base, l_elbow=(-0.27, 0.80), r_elbow=(0.27, 0.80), l_wrist=(-0.43, 0.80), r_wrist=(0.43, 0.80))
    squat = {"nose": (0, 0.70), "l_shoulder": (-0.11, 0.58), "r_shoulder": (0.11, 0.58),
             "l_elbow": (-0.17, 0.46), "r_elbow": (0.17, 0.46), "l_wrist": (-0.20, 0.36), "r_wrist": (0.20, 0.36),
             "l_hip": (-0.08, 0.30), "r_hip": (0.08, 0.30), "l_knee": (-0.17, 0.24), "r_knee": (0.17, 0.24),
             "l_ankle": (-0.10, 0.0), "r_ankle": (0.10, 0.0)}
    salute = dict(base, r_elbow=(0.25, 0.83), r_wrist=(0.07, 0.94))
    stork = dict(base, r_knee=(0.16, 0.36), r_ankle=(0.08, 0.20))
    return {"STARKIS": stork, "MIERA": base, "ROKAS_AUGSA": up, "ROKAS_SANOS": out, "TUPIENS": squat,
            "SVERIES_L": _lean(base, -24), "SVERIES_R": _lean(base, 24), "SALUTS": salute}


SHAPES = _shapes()


POSTS_X = {1: (CX,), 2: (118, 202)}      # where the guards stand: one in the middle, or two flanking
LOCK = 0.35                 # seconds the pose's outline flashes white as it clicks into place
ANSWER = 1.5                # seconds the officer salutes back
MARCH = 140.0               # lo units a second: the relief guards crossing the steps


class Side:
    """One guard: a player, their round, and where they stand."""

    def __init__(self, i, round_, cx, colour):
        self.i, self.round, self.cx, self.colour = i, round_, cx, colour
        self.pts = {}
        self.hip_x = cx
        self.star_fall = []                             # [x, y, vy]: stars lost
        self.note = ("", 0.0, colour)                   # a line about this guard
        self.lock = 0.0                                 # > 0 just after a pose was taken
        self.salute = 0.0                               # the salute detector's level, for the hand target
        self.marks = []                                 # this watch's posts so far: True held, False lost
        self.pips = 0.0                                 # > 0 while a finished watch's posts flash


class GodaSardze(Game):
    def start(self, ctx):
        self.ctx = ctx
        self.n = len(ctx.players)                       # 1, or 2: a guard on each side of the monument
        if self.n == 2:
            self.pair = rules.Pair(rng=ctx.rng)
            rounds = self.pair.rounds
        else:
            self.pair = None
            rounds = [Round(rng=ctx.rng, flow=getattr(ctx, "flow", None))]
        self.round = rounds[0]
        tints = (ctx.pal.amber, ctx.pal.lite(ctx.pal.tram))
        self.sides = [Side(i, r, POSTS_X[self.n][i], tints[i]) for i, r in enumerate(rounds)]
        for side in self.sides:
            side.pts = self._place(SHAPES["MIERA"], side.cx)
        self.placed = self.n == 1                       # two guards: who stands left is read from the camera
        self.people = []                                # the real people watching, from the camera
        self.fx = getattr(ctx, "fx", None)
        self.clock = 0.0
        self.answer = 0.0                               # > 0 while the officer salutes back
        self.march = None                               # seconds since the guard changed, while the relief marches
        self.tmp = pygame.Surface((W, H), pygame.SRCALPHA, 32)

    @property
    def lead(self):
        return self.pair.lead if self.pair else self.round

    # ------------------------------------------------------------ input
    def _place(self, shape, cx):
        return {n: (cx + x * S, FLOOR - y * S) for n, (x, y) in shape.items()}

    def _read_body(self, side, inp):
        """The player's joints as lo points."""
        f = inp.frame
        if f is None:
            return
        j = dict(f.joints)
        for s_ in ("l_", "r_"):               # the camera may see no lower than the knees:
            hip, knee = j.get(s_ + "hip"), j.get(s_ + "knee")
            if s_ + "ankle" not in j and hip and knee:          # a shin as long as the thigh, straight down
                shin = ((knee[0] - hip[0]) ** 2 + (knee[1] - hip[1]) ** 2) ** 0.5
                j[s_ + "ankle"] = (knee[0], knee[1] - shin) + tuple(knee[2:])      # y is up
        if all(n in j for n in NEED):
            b = f.base
            side.pts = {n: (side.cx + (j[n][0] - b.spot_x) / b.height * S,
                            FLOOR - (j[n][1] - b.ankle_y) / b.height * S) for n in NEED}
            side.hip_x = (side.pts["l_hip"][0] + side.pts["r_hip"][0]) / 2

    def _stand_as_they_stand(self, players):
        """Two guards: the one standing on the left in the room is the left guard on the screen."""
        frames = [p.frame for p in players[:2]]
        if len(frames) < 2 or any(f is None for f in frames):
            return
        self.placed = True
        if frames[0].base.spot_x > frames[1].base.spot_x:
            a, b = self.sides
            a.cx, b.cx = b.cx, a.cx

    def update(self, dt, inp):
        t, pal = self.ctx.t, self.ctx.pal
        self.clock += dt
        if not self.placed:
            self._stand_as_they_stand(inp.players)
        crowd = getattr(inp, "crowd", None)
        self.people = list(crowd.people) if crowd else []
        cheer = bool(crowd and (crowd.cheered or crowd.jumps))
        bodies = []
        for side, p in zip(self.sides, inp.players):
            self._read_body(side, p)
            # the engine's stillness detector: level 1 like stone, 0 moving. The rules want it the other way up
            motion = (1.0 - p.level("NEKUSTIES")) * 1.5
            pose = {"hands_up": p.level("ROKAS_AUGSA"), "arms_out": p.level("ROKAS_SANOS"),
                    "squat": p.level("TUPIENS"), "lean": p.value("SVERIES"), "salute": p.level("SALUTS"),
                    "one_leg": p.level("VIENA_KAJA")}
            bodies.append((pose, motion))
            side.salute = pose["salute"]
        stars = [side.round.stars for side in self.sides]
        if self.pair:
            self.pair.update(dt, bodies, cheer)
        else:
            self.round.update(dt, bodies[0][0], bodies[0][1], cheer)
        sounds = []
        for side, had in zip(self.sides, stars):
            self._react(side, had, dt)
            sounds += [name for name in side.round.sounds if name not in sounds]
        for name in sounds:
            self.ctx.sound(*SOUND.get(name, ("blip", 0.5)))
        if "zibspuldze" in sounds and self.fx:
            self.fx.flash(pal.white, 0.3, 200)
        self.answer = max(0.0, self.answer - dt)
        if self.march is not None:
            step = int(self.march * 3)
            self.march += dt
            if int(self.march * 3) > step:                         # boots on granite, in step
                self.ctx.sound("step", 0.35, pitch=-3 if step % 2 else 0)
            if self.march * MARCH > W + 80:
                self.march = None
        if self.pair:
            if self.pair.done:
                return self._pair_result()
        elif self.round.done:
            res = self.round.result()
            return Result(res["score"], detail=res["details"], title=t("rank." + res["rank"]))
        return None

    def _react(self, side, stars, dt):
        """Turn what this guard's round said into effects and lines on the screen."""
        r, t, pal = side.round, self.ctx.t, self.ctx.pal
        hx, hy = side.pts["nose"][0], side.pts["nose"][1] - 16
        for key, fields in r.messages:
            text = t("say." + key, **fields)
            if key == "reached":
                self._fx("good", hx, hy, text)
                side.lock = LOCK                             # the pose's outline flashes white behind the guard
                self.ctx.sound("thud", 0.35, pitch=7)        # and the heels click
                if self.fx:                                  # the pose clicks into place
                    self.fx.ring(side.cx, FLOOR - 40, 10, 46, pal.plaster, 0.35, 1)
                if r.pose == "SALUTS":
                    self._saluted(side)
            elif key in ("held", "stone"):
                self._fx("big" if key == "stone" else "good", hx, hy, text)
                side.marks.append(True)
                if self.fx:
                    n = self.fx.combo(window=60.0)           # holds kept in a row climb a scale
                    self.ctx.combo_sound(n, 0.7)
                    if key == "stone":                       # like stone: grey chips fly off the guard
                        self.fx.shards(side.cx, FLOOR - 50, pal.concrete, 10, 70)
                        self.fx.dust(side.cx, FLOOR, 10, width=30)
                        self.ctx.sound("thud", 0.6, pitch=-5)
            elif key in ("moved", "broke", "late"):
                self._fx("bad", hx, hy, None)
                if self.fx:
                    self.fx.break_combo()
                    self.ctx.sound("hurt", 0.5)
                side.note = (text, 1.6, pal.carmine)
                side.marks.append(False)
            elif key == "change":
                self._changed(side, text)
            elif key == "out":
                side.note = (text, 9.0, pal.carmine)
            elif key == "bonus":
                if self.n == 2:
                    self._fx("big", side.cx, 70, text)
                elif self.fx:                                # under the change-of-guard call, by the boots
                    self.fx.burst(side.cx, 140, pal.amber, 20, 100)
                    self.fx.pop(text, side.cx, 140, pal.amber, 1.5, life=2.2, rise=10)
            elif key == "heckle":
                side.note = (text, 1.4, pal.daugava)
            elif key == "crowd":
                self._fx("big", side.cx, 120, text)
            elif key == "pair":
                self._fx("good", side.cx, 104, text)
        if r.stars < stars:
            side.star_fall.append([self._star_x(side, r.stars), 10, 0.0])
        for s in side.star_fall:
            s[2] += 260 * dt
            s[1] += s[2] * dt
        side.star_fall = [s for s in side.star_fall if s[1] < H + 10]
        side.note = (side.note[0], side.note[1] - dt, side.note[2])
        side.lock = max(0.0, side.lock - dt)
        if side.pips > 0:
            side.pips -= dt
            if side.pips <= 0:
                side.marks = []                              # the new watch starts with empty posts

    def _saluted(self, side):
        """A salute registered: the gloved hand at the brow flashes, a bell rings and
        the officer salutes back, so nobody wonders whether it counted."""
        pal, pts = self.ctx.pal, side.pts
        nose = pts["nose"]
        hand = min(("l_wrist", "r_wrist"), key=lambda n: (pts[n][0] - nose[0]) ** 2 + (pts[n][1] - nose[1]) ** 2)
        x, y = pts[hand]
        self.answer = ANSWER
        self.ctx.sound("bell", 0.7)
        if self.fx:
            self.fx.sparks(x, y, pal.white, 12, 110)
            self.fx.ring(x, y, 2, 24, pal.amber, 0.45, 2)
            self.fx.ring(x, y, 1, 13, pal.plaster, 0.3, 1)
            self.fx.hitstop(0.06)
            self.fx.flash(pal.plaster, 0.1, 60)

    def _changed(self, side, text):
        """The change of the guard: a big call, the officer salutes, two relief guards
        march across the steps in step, and the watch's posts flash before they clear."""
        pal = self.ctx.pal
        side.pips = 1.6
        self.answer = ANSWER + 0.5
        self.march = 0.0
        self.ctx.sound("clap", 0.6)
        if not self.fx:
            return
        if self.n == 2:
            side.note = (text, 3.0, pal.amber)
            self.fx.confetti(n=30)
            return
        self.fx.banner(text, pal.amber, 3.0, 2.4, y=60)
        self.fx.pop(self.ctx.t("say.watch", n=side.round.watch), CX, 100, pal.plaster, 1.5, life=2.2, rise=4)
        self.fx.flash(pal.plaster, 0.15, 80)
        self.fx.shake(0.15)
        self.fx.confetti()

    def _star_x(self, side, i):
        """Stars sit in the top corner on the guard's own side of the screen."""
        if self.n == 2 and side.cx > CX:
            return W - 12 - i * 14
        return 12 + i * 14

    def _pair_result(self, **more):
        res = self.pair.result()
        return Result(res["score"], detail=dict(res["details"], **more), scores=res["by"])

    def abort(self):
        if self.pair:
            return self._pair_result(left_early=True)
        res = self.round.result()
        return Result(res["score"], detail=dict(res["details"], left_early=True))

    def _fx(self, kind, x, y, text):
        if self.fx:
            getattr(self.fx, kind)(x, y, text)

    # ------------------------------------------------------------ drawing
    def draw(self, g):
        pal, lo = g.pal, g.lo
        self._scene(g)
        self._officer(g)
        self._crowd(g)
        self._relief(g)
        for side in self.sides:
            if side.round.phase in ("CALL", "HOLD"):
                self._ghost(g, side)
        for side in self.sides:
            if self.n == 2:                                             # a mat in the player's colour
                pygame.draw.rect(lo, side.colour, (side.cx - 14, FLOOR + 3, 28, 3))
            self._guard(lo, side.pts, pal, blink=(self.clock + side.i * 1.7) % 4.1 < 0.12)
            self._pigeon(g, side)
        self._watchers(g)
        self._hud(g)

    def _scene(self, g):
        lo, pal = g.lo, g.pal
        sky = pal.lite(pal.tram, 0.45)
        lo.fill(sky)
        pygame.draw.rect(lo, pal.lite(sky, 0.12), (0, 70, W, 40))       # the sky pales toward the roofs
        pygame.draw.rect(lo, pal.lite(sky, 0.24), (0, 110, W, 42))
        clouds = self.ctx.image("makoni.png")                           # photographed clouds, drifting slowly
        clouds.set_alpha(80)
        cw = clouds.get_width()
        off = -int(self.clock * 2.0) % cw
        lo.blit(clouds, (off - cw, 4))
        lo.blit(clouds, (off, 4))
        lo.blit(self._square_layer(), (0, 0))
        g.text(self.ctx.t("inscription"), CX, 38, pal.dark(pal.concrete, 0.45), align="center")

    def _square_layer(self):
        """The square, built once from the digitized photos: lindens along the boulevard,
        the stone monument, its red granite steps, carnations at the foot and the cobbles."""
        if getattr(self, "_square", None) is not None:
            return self._square
        img = self.ctx.image
        sq = pygame.Surface((W, H), pygame.SRCALPHA, 32)
        trees = [img(f"liepa_{i}.png") for i in range(3)]
        for i, x in enumerate(range(-14, W, 38)):
            tree = trees[(i * 2) % 3]
            if i % 2:
                tree = pygame.transform.flip(tree, True, False)
            sq.blit(tree, (x, 154 - tree.get_height() + (i * 5) % 7))
        sq.blit(img("piemineklis.png"), (100, 0))
        sq.blit(img("pakapieni.png"), (76, 140))
        for name, x, y, flip in (("ziedi_0", 84, 129, False), ("ziedi_1", 104, 130, False),
                                 ("ziedi_1", 190, 130, True), ("ziedi_0", 210, 129, True)):
            sq.blit(pygame.transform.flip(img(name + ".png"), flip, False), (x, y))
        sq.blit(img("brugis.png"), (0, 152))
        self._square = sq
        return sq

    @staticmethod
    def _guard(surf, p, pal, flat=None, blink=False):
        """A body drawn joint by joint as a guard in a greatcoat. flat = one colour, for the ghost."""
        if not flat:                                                    # an ink outline first, as the other drawn people have
            ink = pal.balsam
            for a, b in BONES:
                pygame.draw.line(surf, ink, p[a], p[b], 8)
            sh, hp = (p["l_shoulder"], p["r_shoulder"]), (p["r_hip"], p["l_hip"])
            pygame.draw.polygon(surf, ink, [(sh[0][0] - 4, sh[0][1] - 3), (sh[1][0] + 4, sh[1][1] - 3),
                                            (hp[0][0] + 5, hp[0][1] + 7), (hp[1][0] - 5, hp[1][1] + 7)])
            for n in ("l_wrist", "r_wrist"):
                pygame.draw.circle(surf, ink, p[n], 4)
            pygame.draw.circle(surf, ink, p["nose"], 7)
            pygame.draw.rect(surf, ink, (p["nose"][0] - 8, p["nose"][1] - 10, 17, 8))
        coat = flat or pal.dark(pal.verdigris, 0.55)
        dark = flat or pal.balsam
        glove = flat or pal.plaster
        for a, b in BONES[:4]:
            pygame.draw.line(surf, dark, p[a], p[b], 6)
        for n in ("l_ankle", "r_ankle"):
            pygame.draw.rect(surf, dark, (p[n][0] - 4, p[n][1] - 3, 9, 4))
        body = [p["l_shoulder"], p["r_shoulder"], p["r_hip"], p["l_hip"]]
        wide = [(body[0][0] - 3, body[0][1] - 2), (body[1][0] + 3, body[1][1] - 2),
                (body[2][0] + 4, body[2][1] + 6), (body[3][0] - 4, body[3][1] + 6)]
        pygame.draw.polygon(surf, coat, wide)
        for a, b in BONES[4:]:
            pygame.draw.line(surf, coat, p[a], p[b], 5)
        for n in ("l_wrist", "r_wrist"):
            pygame.draw.circle(surf, glove, p[n], 3)
        hx, hy = p["nose"]
        pygame.draw.circle(surf, flat or SKIN, (hx, hy), 6)
        pygame.draw.rect(surf, coat, (hx - 7, hy - 9, 15, 5))           # the cap
        pygame.draw.rect(surf, flat or pal.carmine, (hx - 7, hy - 5, 15, 2))
        if flat:
            return
        pygame.draw.rect(surf, pal.lite(coat, 0.18), (hx - 6, hy - 9, 5, 1))   # light on the cap's crown
        pygame.draw.rect(surf, pal.balsam, (hx - 5, hy - 3, 11, 1))     # the peak's shadow
        ey = hy - 1                                                     # a stern face that still blinks
        if blink:
            surf.fill(pal.balsam, (hx - 3, ey + 1, 2, 1))
            surf.fill(pal.balsam, (hx + 2, ey + 1, 2, 1))
        else:
            surf.fill(pal.balsam, (hx - 3, ey, 2, 2))
            surf.fill(pal.balsam, (hx + 2, ey, 2, 2))
        surf.fill(pal.dark(SKIN, 0.25), (hx - 1, ey + 4, 3, 1))
        for n in ("l_ankle", "r_ankle"):                                # polished boots catch the light
            surf.fill(pal.lite(pal.balsam, 0.35), (p[n][0] - 2, p[n][1] - 2, 3, 1))
        mx = (body[2][0] + body[3][0]) / 2                              # belt and buttons
        my = (body[2][1] + body[3][1]) / 2
        pygame.draw.line(surf, pal.plaster, (wide[3][0] + 1, my + 1), (wide[2][0] - 1, my + 1), 2)
        cx, cy = (body[0][0] + body[1][0]) / 2, (body[0][1] + body[1][1]) / 2
        for k in (0.25, 0.5, 0.75):
            surf.set_at((int(cx + (mx - cx) * k), int(cy + (my - cy) * k)), pal.amber)
        ax = (p["l_shoulder"][0] + p["l_elbow"][0]) / 2                 # the flag on the sleeve
        ay = (p["l_shoulder"][1] + p["l_elbow"][1]) / 2
        pygame.draw.rect(surf, pal.carmine, (ax - 2, ay - 2, 5, 5))
        pygame.draw.rect(surf, pal.white, (ax - 2, ay, 5, 1))

    def _ghost(self, g, side):
        """The pose to take, as a see-through shape behind the guard."""
        r, pal = side.round, g.pal
        shape = self._place(SHAPES[r.pose], side.hip_x)
        self.tmp.fill((0, 0, 0, 0))
        if r.phase == "CALL":
            col, alpha = pal.amber, 110 + int(60 * math.sin(self.clock * 10))
        elif side.lock > 0:                                             # just taken: a white outline that fades
            col, alpha = pal.white, 70 + int(185 * side.lock / LOCK)
        else:
            col, alpha = pal.verdigris, 90
        self._guard(self.tmp, shape, pal, flat=col)
        self.tmp.set_alpha(alpha)
        g.lo.blit(self.tmp, (0, 0))
        if r.phase == "CALL" and r.pose == "SALUTS":
            # where the hand goes: a ring at the brow that tightens as the hand gets there
            x, y = (round(v) for v in shape["r_wrist"])
            near = min(1.0, side.salute / 0.7)
            rad = 10 - int(6 * near) + (int(self.clock * 6) % 2 if near < 1 else 0)
            pygame.draw.circle(g.lo, pal.balsam, (x, y), rad + 1, 3)
            pygame.draw.circle(g.lo, pal.white if near >= 1 else pal.amber, (x, y), rad, 1)

    @staticmethod
    def _person(lo, x, floor, shirt, legs, h=34, hat=None, arm_up=False, flip=False, salute=False):
        """A small bystander made of blocks. x is the middle of the feet."""
        x, floor = int(x), int(floor)
        k = h / 34.0
        w = max(6, int(11 * k))
        body_h, leg_h, head = int(13 * k), int(12 * k), max(5, int(8 * k))
        top = floor - leg_h - body_h
        ink = (24, 28, 30)
        pygame.draw.rect(lo, ink, (x - w // 2 - 1, top - 1, w + 2, body_h + leg_h + 1))   # outline
        pygame.draw.rect(lo, ink, (x - head // 2 - 1, top - head - 1, head + 2, head + 2))
        if hat:
            pygame.draw.rect(lo, ink, (x - head // 2 - 2, top - head - 3, head + 4, 5))
        pygame.draw.rect(lo, legs, (x - w // 2, floor - leg_h, w // 2 - 1, leg_h))
        pygame.draw.rect(lo, legs, (x + 1, floor - leg_h, w // 2 - 1, leg_h))
        pygame.draw.rect(lo, shirt, (x - w // 2, top, w, body_h))
        d = -1 if flip else 1
        if salute:                                           # the hand at the cap's peak, elbow out
            sx, hx, hy = x + d * (w // 2) + d, x + d * 3, top - head + 1
            ex, ey = sx + d * 6, top - 2
            pygame.draw.line(lo, ink, (sx, top + 2), (ex, ey), 5)
            pygame.draw.line(lo, ink, (ex, ey), (hx, hy), 5)
            pygame.draw.line(lo, shirt, (sx, top + 2), (ex, ey), 3)
            pygame.draw.line(lo, shirt, (ex, ey), (hx, hy), 3)
        elif arm_up:
            pygame.draw.rect(lo, shirt, (x + d * (w // 2) - (0 if d > 0 else 2), top - int(7 * k), 3, int(9 * k)))
        else:
            pygame.draw.rect(lo, shirt, (x + d * (w // 2) - (0 if d > 0 else 2), top + 1, 3, int(10 * k)))
        pygame.draw.rect(lo, SKIN, (x - head // 2, top - head, head, head))
        if head >= 7:                                        # two dot eyes, looking the way they face
            ey = top - head + head // 2
            lo.set_at((x - 1 - (1 if flip else 0), ey), ink)
            lo.set_at((x + 2 - (1 if flip else 0), ey), ink)
        if hat:
            pygame.draw.rect(lo, hat, (x - head // 2 - 1, top - head - 2, head + 2, 3))
        if salute:                                           # the white glove at the peak
            pygame.draw.rect(lo, ink, (x + d * 3 - 3, top - head - 2, 6, 6))
            pygame.draw.rect(lo, (255, 255, 255), (x + d * 3 - 2, top - head - 1, 4, 4))
        return top - head                                    # y of the top of the head

    def _bubble(self, g, text, x, y, ink=None, paper=None):
        pal = g.pal
        ink, paper = ink or pal.balsam, paper or pal.plaster
        w = g.text_width(text) + 8
        bx = max(3, min(W - w - 3, x - w / 2))
        pygame.draw.rect(g.lo, ink, (bx - 1, y - 1, w + 2, 16))
        pygame.draw.rect(g.lo, paper, (bx, y, w, 14))
        pygame.draw.polygon(g.lo, paper, [(x - 3, y + 13), (x + 3, y + 13), (x, y + 19)])
        g.text(text, bx + 4, y + 1, ink)

    def _officer(self, g):
        r, pal = self.lead, g.pal
        calling = r.phase == "CALL" or (r.phase == "REST" and r.t < 0.9) or r.phase == "READY"
        coat = pal.dark(pal.verdigris, 0.55)
        top = self._person(g.lo, 40, 164, coat, pal.balsam, h=40, hat=pal.carmine,
                           arm_up=r.phase == "CALL" and int(self.clock * 6) % 2 == 0, salute=self.answer > 0)
        if not calling:
            return
        key = "cmd." + r.pose if r.phase == "CALL" else "hud.ready" if r.phase == "READY" else "cmd.BRIVI"
        self._bubble(g, self.ctx.t(key), 58, top - 24)

    def _crowd(self, g):
        r, pal = self.lead, g.pal
        lo = g.lo
        hold = r.phase == "HOLD"
        for i, c in enumerate(r.crowd):
            if not c["on"] and not (hold and r.t > c["at"] - 0.8):
                continue
            since = r.t - c["at"] if hold else 9.0
            walk = max(0.0, min(1.0, (since + 0.8) / 0.8)) if hold else 1.0
            if c["kind"] == "turists":
                x = W + 20 - walk * (44 + i * 30)
                top = self._person(lo, x, 166, pal.brick, pal.daugava, h=38, hat=pal.plaster, flip=True)
                if c["on"] and since < 2.4 and hold:
                    self._bubble(g, self.ctx.t("tourist." + c["line"]), x - 10, top - 22)
            elif c["kind"] == "zibspuldze":
                x = W + 20 - walk * (44 + i * 30)
                top = self._person(lo, x, 168, pal.amber, pal.tram, h=36, arm_up=True, flip=True)
                g.sprite(self.ctx.image("fotoaparats.png"), x - 5, top + 5, h=6)    # the camera
                if c["on"] and since < 0.12:
                    pygame.draw.circle(lo, pal.white, (int(x - 10), int(top + 2)), 6)
            elif c["kind"] == "berns":
                x = 96 + math.sin(self.clock * 3 + i) * 10 - (1 - walk) * 120
                top = self._person(lo, x, 170, pal.carmine, pal.tram, h=22,
                                   arm_up=int(self.clock * 5) % 2 == 0)
                pygame.draw.line(lo, pal.balsam, (x + 5, top), (x + 9, top - 16), 1)  # a balloon
                g.sprite(self.ctx.image("balons.png"), x + 9, top - 14, h=12, anchor="midbottom")
                if c["on"] and since < 2.2 and hold:
                    self._bubble(g, self.ctx.t("tourist." + c["line"]), x + 4, top - 44)
        if r.laugh > 0 and r.phase != "END":
            g.text(self.ctx.t("tourist.haha"), 270, 96 - (1.4 - r.laugh) * 10, pal.plaster, align="center",
                   shadow=pal.balsam)

    def _relief(self, g):
        """Two relief guards marching across the steps, right to left, after a change of the guard."""
        if self.march is None:
            return
        pal = g.pal
        coat = pal.dark(pal.verdigris, 0.55)
        lead = W + 20 - self.march * MARCH
        for k in range(2):
            x = lead + k * 22
            if -12 < x < W + 12:
                bob = (int(self.march * 6) + k) % 2
                top = self._person(g.lo, x, 152 - bob, coat, pal.balsam, h=34, hat=pal.carmine, flip=True)
                pygame.draw.line(g.lo, pal.balsam, (int(x) + 4, top + 4), (int(x) + 4, top - 12), 1)   # the rifle

    def _watchers(self, g):
        """The real people standing behind the player, seen from the back along
        the bottom edge. Their hands go up when theirs do: they are the hecklers."""
        pal = g.pal
        shirts = (pal.brick, pal.tram, pal.amber, pal.carmine, pal.verdigris)
        for i, p in enumerate(self.people[:6]):
            up = getattr(p, "hands_up", False)
            hop = 3 if getattr(p, "jumped", False) or (up and int(self.clock * 8) % 2) else 0
            x = max(10, min(W - 10, p.x))
            col = shirts[getattr(p, "id", i) % len(shirts)]
            top = self._person(g.lo, x, H + 14 - hop, col, pal.balsam, h=40)
            pygame.draw.rect(g.lo, pal.dark(pal.brick, 0.5), (int(x) - 4, top, 9, 9))     # the back of a head
            if up:
                for d in (-1, 1):
                    pygame.draw.rect(g.lo, col, (int(x) + d * 7 - 1, top - 6, 3, 12))

    def _pigeon(self, g, side):
        """A pigeon that picks the guard's cap as its perch for the length of a hold."""
        r = side.round
        bird = next((c for c in r.crowd if c["kind"] == "balodis"), None)
        if bird is None or r.phase != "HOLD" or r.t < bird["at"] - 0.6:
            return
        hx, hy = side.pts["nose"]
        f = max(0.0, min(1.0, (r.t - (bird["at"] - 0.6)) / 0.6))
        x = hx + bird["side"] * (1 - f) * 150
        y = hy - 9 - (1 - f) * (1 - f) * 70
        bob = math.sin(self.clock * 14) * 1.5 if f < 1 else 0
        g.sprite(self.ctx.image("balodis.png"), x, y + bob, h=15, anchor="midbottom", flip=bird["side"] > 0)

    def _star(self, lo, x, y, col, r=6):
        pts = []
        for i in range(10):
            a = -math.pi / 2 + i * math.pi / 5
            rr = r if i % 2 == 0 else r * 0.45
            pts.append((x + math.cos(a) * rr, y + math.sin(a) * rr))
        pygame.draw.polygon(lo, col, pts)

    def _pips(self, lo, side, pal):
        """The watch's eight posts as pips under the stars: green held, red lost, the
        current one blinking. When the guard changes they all flash before they clear."""
        r = side.round
        now = r.post_in_watch if r.phase in ("CALL", "HOLD") and not side.pips else 0
        flash = side.pips > 0 and int(side.pips * 10) % 2 == 0
        for i in range(rules.POSTS):
            x, y = 5 + i * 6, 19
            pygame.draw.rect(lo, pal.balsam, (x, y, 6, 6))
            if flash:
                col = pal.white
            elif i < len(side.marks):
                col = pal.verdigris if side.marks[i] else pal.carmine
            elif i == now - 1:
                col = pal.amber if int(self.clock * 4) % 2 else pal.plaster
            else:
                col = pal.dark(pal.concrete, 0.3)
            pygame.draw.rect(lo, col, (x + 1, y + 1, 4, 4))

    def _hud(self, g):
        r, pal, t, lo = self.lead, g.pal, self.ctx.t, g.lo
        two = self.n == 2
        for side in self.sides:
            sr = side.round
            for i in range(rules.STARS):
                self._star(lo, self._star_x(side, i), 10, pal.amber if i < sr.stars else pal.dark(pal.concrete, 0.3))
            for x, y, _ in side.star_fall:
                self._star(lo, x, y, pal.amber)
            right = two and side.cx > CX
            if two:                                     # each guard's score under their stars
                g.text(str(sr.score), W - 4 if right else 4, 20, pal.dark(side.colour, 0.45),
                       align="right" if right else "left")
            half = 35 if two else 50                    # the bar under this guard's feet
            if sr.phase == "CALL":
                left = max(0.0, 1.0 - sr.t / sr.reach_left)
                pygame.draw.rect(lo, pal.balsam, (side.cx - half - 1, 166, half * 2 + 2, 8))
                pygame.draw.rect(lo, pal.amber, (side.cx - half, 167, int(half * 2 * left), 6))
            elif sr.phase == "HOLD":
                near = max(0.0, min(1.0, sr.motion / rules.MOVE_LIMIT))
                col = pal.verdigris if near < 0.5 else pal.amber if near < 0.85 else pal.carmine
                pygame.draw.rect(lo, pal.balsam, (side.cx - half - 1, 166, half * 2 + 2, 8))
                pygame.draw.rect(lo, col, (side.cx - half, 167, int(half * 2 * sr.hold_progress), 6))
                if not two:
                    g.text(str(max(1, math.ceil(sr.hold_left))), side.cx + 58, 162, pal.plaster, scale=1,
                           shadow=pal.balsam)
            if side.note[1] > 0 and two:
                g.text(side.note[0], side.cx, 62, side.note[2], align="center", shadow=pal.plaster, layer="hd")
            elif side.note[1] > 0:                      # one guard: big, on a plate, below the command
                y = 50 if sr.phase == "END" else 33
                g.text(side.note[0], CX, y, side.note[2], scale=2, align="center", layer="hd", plate=pal.plaster)
        if not two:
            g.text(t("hud.score", n=r.score), W - 4, 3, pal.balsam, align="right")
            if self.ctx.record:
                g.text(t("hud.record", n=self.ctx.record), W - 4, 15, pal.daugava, align="right")
        if two and r.post:
            g.text(t("hud.post", i=r.post_in_watch, n=rules.POSTS), CX, 50, pal.daugava, align="center")
        elif not two:
            self._pips(lo, self.sides[0], pal)

        calling = next((s.round for s in self.sides if s.round.phase == "CALL"), None)
        if calling:                                     # the command stays up while anyone still has to take it
            g.text(t("cmd." + calling.pose), CX, 4, pal.carmine, scale=2, align="center", shadow=pal.plaster,
                   layer="hd")
        elif r.phase == "HOLD":
            g.text(t("hud.still"), CX, 4, pal.daugava, scale=2, align="center", shadow=pal.plaster, layer="hd")
        elif r.phase == "REST":
            g.text(t("cmd.BRIVI"), CX, 4, pal.verdigris, scale=2, align="center", shadow=pal.balsam, layer="hd")
        elif r.phase == "READY":
            g.text(t("hud.ready"), CX, 4, pal.daugava, scale=2, align="center", shadow=pal.plaster, layer="hd")


#          rules sound -> (engine sound, volume)
SOUND = {"call": ("blip", 0.9), "reached": ("hit", 0.6), "held": ("coin", 0.8), "fail": ("miss", 1.0),
         "out": ("lose", 1.0), "change": ("fanfare", 1.0), "turists": ("chatter", 0.45), "berns": ("giggle", 0.45),
         "balodis": ("coo", 0.55), "zibspuldze": ("shutter", 0.6)}
