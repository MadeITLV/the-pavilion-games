"""Drawing helpers for the shell screens: animated move demonstrations, body
figures, the hand cursor with its dwell ring, and speech-bubble callouts.

Everything here only draws; the screens in app.py decide what and when.
"""
import math
import pygame

from .palette import pal
from .sources.keyboard import Puppet

BONES = [("l_shoulder", "r_shoulder"), ("l_hip", "r_hip"), ("l_shoulder", "l_hip"),
         ("r_shoulder", "r_hip"), ("l_shoulder", "l_elbow"), ("l_elbow", "l_wrist"),
         ("r_shoulder", "r_elbow"), ("r_elbow", "r_wrist"), ("l_hip", "l_knee"),
         ("l_knee", "l_ankle"), ("r_hip", "r_knee"), ("r_knee", "r_ankle")]

K = pygame
# One loop of each library move, played by a puppet: (period s, [(t, key, down)], mouse path)
# The mouse path, when given, moves the puppet's right hand: [(t, x, y)] in screen units.
SCRIPTS = {
    "jump": (1.6, [(0.45, K.K_SPACE, True), (0.5, K.K_SPACE, False)], None),
    "squat": (2.2, [(0.3, K.K_DOWN, True), (1.4, K.K_DOWN, False)], None),
    "stand": (2.2, [(0.3, K.K_DOWN, True), (1.4, K.K_DOWN, False)], None),
    "lane": (3.2, [(0.3, K.K_RIGHT, True), (1.1, K.K_LEFT, True), (1.9, K.K_LEFT, True),
                   (2.7, K.K_RIGHT, True)], None),
    "lean": (2.6, [(0.2, K.K_e, True), (1.0, K.K_e, False), (1.4, K.K_q, True), (2.2, K.K_q, False)],
             None),
    "flap": (1.0, [(0.15, K.K_f, True), (0.2, K.K_f, False)], None),
    "arms_out": (2.6, [(0.3, K.K_g, True), (2.1, K.K_g, False)], None),
    "swing": (1.5, [], [(0.0, 236, 40), (0.55, 236, 40), (0.72, 110, 150), (1.5, 236, 40)]),
    "kick": (1.8, [(0.3, K.K_d, True), (1.2, K.K_a, True)], None),
    # shown as the grab any webcam sees: a hand up, then down fast
    "lunge": (1.8, [], [(0.0, 214, 112), (0.4, 214, 112), (0.9, 216, 52), (1.15, 216, 52), (1.3, 214, 112),
                        (1.8, 214, 112)]),
    "hand_to_mouth": (1.4, [(0.35, K.K_m, True)], None),
    "wave": (2.6, [(0.2, K.K_v, True), (2.2, K.K_v, False)], None),
    "hands_up": (2.6, [(0.3, K.K_u, True), (2.1, K.K_u, False)], None),
    "hands_low": (2.6, [(0.3, K.K_b, True), (2.1, K.K_b, False)], None),
    # not a game move: how to pick on the shell screens (raise a hand, point, hold still)
    "point": (3.0, [], [(0.0, 200, 175), (0.5, 200, 175), (1.0, 290, 24), (2.6, 292, 26), (3.0, 200, 175)]),
    "run": (2.6, [(0.2, K.K_t, True), (2.3, K.K_t, False)], None),
    "clap": (1.6, [(0.3, K.K_c, True), (0.35, K.K_c, False)], None),
    "one_leg": (3.0, [(0.3, K.K_z, True), (2.5, K.K_z, False)], None),
    "reach": (3.0, [(0.3, K.K_h, True), (1.2, K.K_h, False), (1.7, K.K_y, True), (2.6, K.K_y, False)],
              None),
    "step": (3.6, [(0.3, K.K_w, True), (1.2, K.K_s, True), (2.1, K.K_s, True), (3.0, K.K_w, True)],
             None),
    "still": (3.4, [(0.1, K.K_t, True), (1.0, K.K_t, False)], None),       # run, then freeze
    "energy": (2.4, [(0.1, K.K_t, True), (0.5, K.K_c, True), (0.55, K.K_c, False),
                     (1.4, K.K_c, True), (1.45, K.K_c, False), (2.2, K.K_t, False)], None),
    "steer": (3.4, [(0.2, K.K_PERIOD, True), (1.4, K.K_PERIOD, False), (1.7, K.K_COMMA, True),
                    (2.9, K.K_COMMA, False)], None),
}
FLOOR_Y = -1.0 + 0.08          # the puppet's ankle height when standing, metres
DEMO_HEIGHT = 1.75             # the puppet's height, metres


class Demo:
    """A puppet that performs one move over and over, for showing how it is done."""

    def __init__(self, kind, phase=0.0):
        self.kind = kind if kind in SCRIPTS else None
        self.period, self.keys, self.path = SCRIPTS.get(kind, (2.0, [], None))
        self.puppet = Puppet()
        self.puppet.mouse_hand = "right" if self.path else None
        self.t = phase % self.period
        self._body = self.puppet.body()

    def _mouse(self, t):
        pts = self.path
        for (t0, x0, y0), (t1, x1, y1) in zip(pts, pts[1:]):
            if t0 <= t <= t1:
                f = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
                return x0 + (x1 - x0) * f, y0 + (y1 - y0) * f
        return pts[-1][1], pts[-1][2]

    def step(self, dt):
        p = self.puppet
        steps = max(1, int(math.ceil(dt / (1 / 60))))
        h = dt / steps
        for _ in range(steps):
            t0, t1 = self.t, self.t + h
            for at, key, down in self.keys:
                if t0 <= at < t1 or (t1 >= self.period and at < t1 - self.period):
                    p.key(key, down)
            if t1 >= self.period:
                # a fresh loop: let go of everything and walk back to the middle
                for key in list(p.keys):
                    p.key(key, False)
                p.lane = 0
                p.zlane = 0
            self.t = t1 % self.period
            if self.path:
                p.mouse = self._mouse(self.t)
            p.step(h)
        self._body = p.body()

    def body(self):
        return self._body


def figure_points(body, cx, floor_y, height, ref_x=0.0, ref_floor=FLOOR_Y, ref_height=DEMO_HEIGHT):
    """Screen points (lo units) for a body in metres: feet at (cx, floor_y), the
    whole standing body `height` lo units tall. Mirror view: right hand on the right."""
    s = height / max(0.5, ref_height)
    return s, {n: (cx + (x - ref_x) * s, floor_y - (y - ref_floor) * s, z)
               for n, (x, y, z) in body.joints.items()}


def draw_figure(surf, body, cx, floor_y, height, color, ref_x=0.0, ref_floor=FLOOR_Y,
                ref_height=DEMO_HEIGHT, depth_cue=True, outline=None, hands=None, shadow=True):
    """A flat, solid body figure like the see-through people, drawn on `surf` in lo units.
    Hands and feet that come toward the camera are drawn bigger, so a lunge or a
    kick reads in a front view. `hands` gives the hands their own colour."""
    if body is None or len(body.joints) < 4:
        return
    s, p = figure_points(body, cx, floor_y, height, ref_x, ref_floor, ref_height)
    limb = max(2, round(0.10 * s))
    z0 = sum(p[n][2] for n in ("l_hip", "r_hip") if n in p) / max(1, sum(1 for n in ("l_hip", "r_hip") if n in p)) \
        if any(n in p for n in ("l_hip", "r_hip")) else 2.5

    # A knee bent toward the camera is invisible from the front. Show it splayed
    # outward instead, as knees really go in a squat.
    for side, sign in (("l", -1), ("r", 1)):
        hip, knee, ankle = p.get(side + "_hip"), p.get(side + "_knee"), p.get(side + "_ankle")
        if hip and knee and ankle:
            fwd = (hip[2] + ankle[2]) / 2 - knee[2]
            if fwd > 0.02:
                p[side + "_knee"] = (knee[0] + sign * fwd * s * 0.9, knee[1], knee[2])

    def xy(n):
        return (round(p[n][0]), round(p[n][1]))

    # a shadow on the floor, so a jump visibly leaves the ground
    if shadow:
        sw = round(0.34 * s)
        pygame.draw.ellipse(surf, pal.dark(pal.daugava, 0.45),
                            (round(cx - sw), round(floor_y - 1), sw * 2, max(2, round(0.05 * s))))

    def paint(col, grow):
        for a, c in BONES:
            if a in p and c in p:
                pygame.draw.line(surf, col, xy(a), xy(c), limb + grow * 2)
                pygame.draw.circle(surf, col, xy(c), (limb + grow * 2) // 2 + grow)
        if all(n in p for n in ("l_shoulder", "r_shoulder", "r_hip", "l_hip")):
            poly = [xy("l_shoulder"), xy("r_shoulder"), xy("r_hip"), xy("l_hip")]
            pygame.draw.polygon(surf, col, poly)
            if grow:
                pygame.draw.polygon(surf, col, poly, grow * 2)
        if "nose" in p:
            pygame.draw.circle(surf, col, xy("nose"), max(3, round(0.12 * s)) + grow)
        for n in ("l_wrist", "r_wrist", "l_ankle", "r_ankle"):
            if n in p:
                near = max(0.0, z0 - p[n][2] - 0.12) if depth_cue else 0.0
                r = max(2, round(0.06 * s * (1.0 + 5.0 * near))) + grow
                hand = n.endswith("wrist") and not grow and hands is not None
                pygame.draw.circle(surf, hands if hand else col, xy(n), r)
                if near > 0.2 and not grow:          # coming at you: rings around it
                    pygame.draw.circle(surf, pal.plaster, xy(n), r + 3, 1)
                    pygame.draw.circle(surf, pal.plaster, xy(n), r + 6, 1)

    if outline is not None:
        paint(outline, 1)
    paint(color, 0)
    return p


def head_point(body, cx, floor_y, height, **ref):
    """Where the top of the head of a figure drawn with these numbers is, lo units."""
    _, p = figure_points(body, cx, floor_y, height, **ref)
    if "nose" in p:
        return p["nose"][0], p["nose"][1] - 0.2 * height / 1.75 * 1.0
    ys = [v[1] for v in p.values()]
    return cx, min(ys)


# ---- cursor, rings, callouts ---------------------------------------------------
def ring(surf, center, r, frac, color, width, back=None):
    """An arc that fills clockwise from the top as frac goes 0 to 1 (pixels of surf)."""
    if back is not None:
        pygame.draw.circle(surf, back, center, r, width)
    frac = max(0.0, min(1.0, frac))
    if frac <= 0:
        return
    rect = pygame.Rect(0, 0, r * 2, r * 2)
    rect.center = center
    start = math.pi / 2 - frac * 2 * math.pi
    # pygame's arc leaves holes when thick: draw a few thin ones
    for i in range(width):
        rr = rect.inflate(-2 * i, -2 * i)
        if rr.w > 2:
            pygame.draw.arc(surf, color, rr, start, math.pi / 2, 2)
    if frac >= 1.0:
        pygame.draw.circle(surf, color, center, r, width)


def cursor(g, x, y, progress=0.0, t=0.0):
    """The hand cursor, big enough to follow from 3 m, with the dwell ring around it."""
    k = g.scale
    c = (round(x * k), round(y * k))
    pulse = 0.5 + 0.5 * math.sin(t * 6.0)
    pygame.draw.circle(g.hd, (*pal.balsam, 150), c, round(6.5 * k), max(1, k))
    pygame.draw.circle(g.hd, pal.balsam, c, round(3.5 * k))
    pygame.draw.circle(g.hd, pal.amber, c, round(2.6 * k))
    pygame.draw.circle(g.hd, pal.plaster, (c[0] - k // 2, c[1] - k // 2), max(1, k // 2))
    if progress > 0:
        ring(g.hd, c, round(7 * k), progress, pal.amber, max(2, round(1.6 * k)),
             back=(*pal.balsam, 200))
    else:
        r = round((5.5 + pulse) * k)
        pygame.draw.circle(g.hd, (*pal.amber, 110), c, r, max(1, k // 2))


def callout(g, x, y, text, color=None, back=None, scale=1, layer="hd"):
    """A speech bubble whose tail points down at (x, y), lo units. Kept on screen."""
    color = pal.balsam if color is None else color
    back = pal.plaster if back is None else back
    w = g.text_width(text, scale) + 8 * scale
    h = 12 * scale + 2
    bx = max(2, min(g.W - w - 2, x - w / 2))
    by = max(2, y - h - 5)
    k = g.scale if layer == "hd" else 1
    surf = g.hd if layer == "hd" else g.lo
    rect = pygame.Rect(round(bx * k), round(by * k), round(w * k), round(h * k))
    pygame.draw.rect(surf, pal.balsam, rect.inflate(2 * k, 2 * k), border_radius=3 * k)
    pygame.draw.rect(surf, back, rect, border_radius=3 * k)
    tx = max(bx + 4, min(bx + w - 4, x))
    tail = [(round((tx - 3) * k), rect.bottom - 1), (round((tx + 3) * k), rect.bottom - 1),
            (round(tx * k), round((by + h + 4) * k))]
    pygame.draw.polygon(surf, back, tail)
    g.text(text, bx + 4 * scale, by + 2, color, scale=scale, layer=layer)


def meter(g, x, y, w, h, level, on, color=None, lit=None):
    """A vertical gauge filling upward, with a notch where the move counts."""
    color = pal.concrete if color is None else color
    lit = pal.verdigris if lit is None else lit
    level = max(0.0, min(1.0, level))
    pygame.draw.rect(g.lo, pal.balsam, (x - 1, y - 1, w + 2, h + 2))
    fill = round(h * level)
    pygame.draw.rect(g.lo, lit if level >= on else color, (x, y + h - fill, w, fill))
    ny = y + h - round(h * on)
    pygame.draw.line(g.lo, pal.amber, (x - 3, ny), (x + w + 2, ny))
