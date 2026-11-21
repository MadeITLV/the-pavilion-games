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


class GodaSardze(Game):
    def start(self, ctx):
        self.ctx = ctx
        self.round = Round(rng=ctx.rng, flow=getattr(ctx, "flow", None))
        self.people = []                                # the real people watching, from the camera
        self.fx = getattr(ctx, "fx", None)
        self.clock = 0.0
        self.pts = self._place(SHAPES["MIERA"], CX)     # the guard, in lo units
        self.hip_x = CX
        self.note = ("", 0.0, ctx.pal.plaster)          # a line under the command
        self.star_fall = []                             # [x, y, vy]: stars lost
        self.tmp = pygame.Surface((W, H), pygame.SRCALPHA, 32)

    # ------------------------------------------------------------ input
    def _place(self, shape, cx):
        return {n: (cx + x * S, FLOOR - y * S) for n, (x, y) in shape.items()}

    def _read_body(self, inp):
        """The player's joints as lo points."""
        f = inp.frame
        if f is not None and all(n in f.joints for n in NEED):
            b = f.base
            self.pts = {n: (CX + (f.joints[n][0] - b.spot_x) / b.height * S,
                            FLOOR - (f.joints[n][1] - b.ankle_y) / b.height * S) for n in NEED}
            self.hip_x = (self.pts["l_hip"][0] + self.pts["r_hip"][0]) / 2

    def update(self, dt, inp):
        r, t, pal = self.round, self.ctx.t, self.ctx.pal
        self.clock += dt
        self._read_body(inp)
        # the engine's stillness detector: level 1 like stone, 0 moving. The rules want it the other way up
        motion = (1.0 - inp.level("NEKUSTIES")) * 1.5
        crowd = getattr(inp, "crowd", None)
        self.people = list(crowd.people) if crowd else []
        cheer = bool(crowd and (crowd.cheered or crowd.jumps))
        pose = {"hands_up": inp.level("ROKAS_AUGSA"), "arms_out": inp.level("ROKAS_SANOS"),
                "squat": inp.level("TUPIENS"), "lean": inp.value("SVERIES"), "salute": inp.level("SALUTS"),
                "one_leg": inp.level("VIENA_KAJA")}
        stars = r.stars
        r.update(dt, pose, motion, cheer)
        hx, hy = self.pts["nose"][0], self.pts["nose"][1] - 16
        for key, fields in r.messages:
            text = t("say." + key, **fields)
            if key == "reached":
                self._fx("good", hx, hy, text)
            elif key in ("held", "stone"):
                self._fx("big" if key == "stone" else "good", hx, hy, text)
            elif key in ("moved", "broke", "late"):
                self._fx("bad", hx, hy, None)
                self.note = (text, 1.6, pal.carmine)
            elif key in ("change", "out"):
                self.note = (text, 9.0, pal.amber if key == "change" else pal.carmine)
                if key == "change" and self.fx:
                    self.fx.confetti()
            elif key == "bonus":
                self._fx("big", CX, 70, text)
            elif key == "heckle":
                self.note = (text, 1.4, pal.daugava)
            elif key == "crowd":
                self._fx("big", CX, 120, text)
        if r.stars < stars:
            self.star_fall.append([12 + r.stars * 14, 10, 0.0])
        for s in self.star_fall:
            s[2] += 260 * dt
            s[1] += s[2] * dt
        self.star_fall = [s for s in self.star_fall if s[1] < H + 10]
        self.note = (self.note[0], self.note[1] - dt, self.note[2])
        for name in r.sounds:
            self.ctx.sound(*SOUND.get(name, ("blip", 0.5)))
        if r.flash > 0 and self.fx and "zibspuldze" in r.sounds:
            self.fx.flash(pal.white, 0.3, 200)
        if r.done:
            res = r.result()
            return Result(res["score"], detail=res["details"], title=t("rank." + res["rank"]))
        return None

    def abort(self):
        res = self.round.result()
        return Result(res["score"], detail=dict(res["details"], left_early=True))

    def _fx(self, kind, x, y, text):
        if self.fx:
            getattr(self.fx, kind)(x, y, text)

    # ------------------------------------------------------------ drawing
    def draw(self, g):
        r, pal, lo = self.round, g.pal, g.lo
        self._scene(g)
        self._officer(g)
        self._crowd(g)
        if r.phase in ("CALL", "HOLD"):
            self._ghost(g)
        self._guard(lo, self.pts, pal)
        self._pigeon(g)
        self._watchers(g)
        self._hud(g)

    def _scene(self, g):
        lo, pal = g.lo, g.pal
        lo.fill(pal.lite(pal.tram, 0.45))
        for i, x in enumerate(range(-10, W, 38)):                       # lindens along the boulevard
            h = 46 + (i * 17) % 14
            pygame.draw.rect(lo, pal.dark(pal.brick, 0.5), (x + 14, 150 - h, 4, h))
            pygame.draw.circle(lo, pal.dark(pal.verdigris, 0.25), (x + 16, 150 - h), 17)
            pygame.draw.circle(lo, pal.verdigris, (x + 11, 146 - h), 10)
        pygame.draw.rect(lo, pal.concrete, (140, 0, 40, 34))            # the shaft goes up out of sight
        pygame.draw.rect(lo, pal.lite(pal.concrete, 0.3), (140, 0, 8, 34))
        pygame.draw.rect(lo, pal.dark(pal.plaster, 0.12), (100, 30, 120, 112))
        pygame.draw.rect(lo, pal.plaster, (100, 30, 120, 4))
        pygame.draw.rect(lo, pal.dark(pal.plaster, 0.3), (212, 30, 8, 112))
        g.text(self.ctx.t("inscription"), CX, 38, pal.dark(pal.concrete, 0.3), align="center")
        for i, (x, w) in enumerate(((88, 144), (76, 168))):             # two granite steps
            pygame.draw.rect(lo, pal.dark(pal.brick, 0.25 + 0.1 * i), (x, 140 + i * 6, w, 6))
        pygame.draw.rect(lo, pal.concrete, (0, 152, W, H - 152))
        for y in range(154, H, 6):                                      # cobbles
            for x in range((y // 6 % 2) * 6 - 6, W, 12):
                pygame.draw.rect(lo, pal.dark(pal.concrete, 0.18), (x, y, 11, 1))
                pygame.draw.rect(lo, pal.dark(pal.concrete, 0.18), (x, y, 1, 6))

    @staticmethod
    def _guard(surf, p, pal, flat=None):
        """A body drawn joint by joint as a guard in a greatcoat. flat = one colour, for the ghost."""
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

    def _ghost(self, g):
        """The pose to take, as a see-through shape behind the guard."""
        r, pal = self.round, g.pal
        shape = self._place(SHAPES[r.pose], self.hip_x)
        self.tmp.fill((0, 0, 0, 0))
        if r.phase == "CALL":
            col, alpha = pal.amber, 110 + int(60 * math.sin(self.clock * 10))
        else:
            col, alpha = pal.verdigris, 90
        self._guard(self.tmp, shape, pal, flat=col)
        self.tmp.set_alpha(alpha)
        g.lo.blit(self.tmp, (0, 0))

    @staticmethod
    def _person(lo, x, floor, shirt, legs, h=34, hat=None, arm_up=False, flip=False):
        """A small bystander made of blocks. x is the middle of the feet."""
        x, floor = int(x), int(floor)
        k = h / 34.0
        w = max(6, int(11 * k))
        body_h, leg_h, head = int(13 * k), int(12 * k), max(5, int(8 * k))
        top = floor - leg_h - body_h
        pygame.draw.rect(lo, legs, (x - w // 2, floor - leg_h, w // 2 - 1, leg_h))
        pygame.draw.rect(lo, legs, (x + 1, floor - leg_h, w // 2 - 1, leg_h))
        pygame.draw.rect(lo, shirt, (x - w // 2, top, w, body_h))
        d = -1 if flip else 1
        if arm_up:
            pygame.draw.rect(lo, shirt, (x + d * (w // 2) - (0 if d > 0 else 2), top - int(7 * k), 3, int(9 * k)))
        else:
            pygame.draw.rect(lo, shirt, (x + d * (w // 2) - (0 if d > 0 else 2), top + 1, 3, int(10 * k)))
        pygame.draw.rect(lo, SKIN, (x - head // 2, top - head, head, head))
        if hat:
            pygame.draw.rect(lo, hat, (x - head // 2 - 1, top - head - 2, head + 2, 3))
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
        r, pal = self.round, g.pal
        calling = r.phase == "CALL" or (r.phase == "REST" and r.t < 0.9) or r.phase == "READY"
        coat = pal.dark(pal.verdigris, 0.55)
        top = self._person(g.lo, 40, 164, coat, pal.balsam, h=40, hat=pal.carmine,
                           arm_up=r.phase == "CALL" and int(self.clock * 6) % 2 == 0)
        if not calling:
            return
        key = "cmd." + r.pose if r.phase == "CALL" else "hud.ready" if r.phase == "READY" else "cmd.BRIVI"
        self._bubble(g, self.ctx.t(key), 58, top - 24)

    def _crowd(self, g):
        r, pal = self.round, g.pal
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
                pygame.draw.rect(lo, pal.balsam, (x - 9, top + 2, 7, 5))            # the camera
                if c["on"] and since < 0.12:
                    pygame.draw.circle(lo, pal.white, (int(x - 10), int(top + 2)), 6)
            elif c["kind"] == "berns":
                x = 96 + math.sin(self.clock * 3 + i) * 10 - (1 - walk) * 120
                top = self._person(lo, x, 170, pal.carmine, pal.tram, h=22,
                                   arm_up=int(self.clock * 5) % 2 == 0)
                pygame.draw.line(lo, pal.balsam, (x + 5, top), (x + 9, top - 16), 1)  # a balloon
                pygame.draw.circle(lo, pal.amber, (int(x + 9), int(top - 20)), 5)
                if c["on"] and since < 2.2 and hold:
                    self._bubble(g, self.ctx.t("tourist." + c["line"]), x + 4, top - 44)
        if r.laugh > 0 and r.phase != "END":
            g.text(self.ctx.t("tourist.haha"), 270, 96 - (1.4 - r.laugh) * 10, pal.plaster, align="center",
                   shadow=pal.balsam)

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

    def _pigeon(self, g):
        """A pigeon that picks the guard's cap as its perch for the length of a hold."""
        r = self.round
        bird = next((c for c in r.crowd if c["kind"] == "balodis"), None)
        if bird is None or r.phase != "HOLD" or r.t < bird["at"] - 0.6:
            return
        hx, hy = self.pts["nose"]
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

    def _hud(self, g):
        r, pal, t, lo = self.round, g.pal, self.ctx.t, g.lo
        for i in range(rules.STARS):
            self._star(lo, 12 + i * 14, 10, pal.amber if i < r.stars else pal.dark(pal.concrete, 0.3))
        for x, y, _ in self.star_fall:
            self._star(lo, x, y, pal.amber)
        g.text(t("hud.score", n=r.score), W - 4, 3, pal.balsam, align="right")
        if self.ctx.record:
            g.text(t("hud.record", n=self.ctx.record), W - 4, 15, pal.daugava, align="right")
        if r.post:
            g.text(t("hud.post", i=r.post, n=rules.POSTS), 4, 20, pal.daugava)

        if r.phase == "CALL":
            left = max(0.0, 1.0 - r.t / r.reach_left)
            g.text(t("cmd." + r.pose), CX, 4, pal.carmine, scale=2, align="center", shadow=pal.plaster, layer="hd")
            pygame.draw.rect(lo, pal.balsam, (CX - 51, 166, 102, 8))
            pygame.draw.rect(lo, pal.amber, (CX - 50, 167, int(100 * left), 6))
        elif r.phase == "HOLD":
            g.text(t("hud.still"), CX, 4, pal.daugava, scale=2, align="center", shadow=pal.plaster, layer="hd")
            near = max(0.0, min(1.0, r.motion / rules.MOVE_LIMIT))
            col = pal.verdigris if near < 0.5 else pal.amber if near < 0.85 else pal.carmine
            pygame.draw.rect(lo, pal.balsam, (CX - 51, 166, 102, 8))
            pygame.draw.rect(lo, col, (CX - 50, 167, int(100 * r.hold_progress), 6))
            n = max(1, math.ceil(r.hold_left))
            g.text(str(n), CX + 58, 162, pal.plaster, scale=1, shadow=pal.balsam)
        elif r.phase == "REST":
            g.text(t("cmd.BRIVI"), CX, 4, pal.verdigris, scale=2, align="center", shadow=pal.balsam, layer="hd")
        elif r.phase == "READY":
            g.text(t("hud.ready"), CX, 4, pal.daugava, scale=2, align="center", shadow=pal.plaster, layer="hd")
        if self.note[1] > 0:
            g.text(self.note[0], CX, 24 if r.phase != "END" else 60, self.note[2],
                   scale=1 if r.phase != "END" else 2, align="center", shadow=pal.plaster, layer="hd")


#          rules sound -> (engine sound, volume)
SOUND = {"call": ("blip", 0.9), "reached": ("hit", 0.6), "held": ("coin", 0.8), "fail": ("miss", 1.0),
         "out": ("lose", 1.0), "change": ("fanfare", 1.0), "turists": ("blip", 0.25), "berns": ("jump", 0.3),
         "balodis": ("jump", 0.2), "zibspuldze": ("hit", 0.3)}
