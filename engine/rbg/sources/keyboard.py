"""Keyboard and mouse stand-in: keys pose a puppet skeleton.

The puppet is a full 17-joint body in metres, so registration and every
detector run exactly as they do with the camera.
"""
import math
import pygame
from . import Source
from ..frames import Body, BodiesFrame, hand_from_pointer

RATE = 30.0


def _ease(cur, target, dt, speed):
    step = speed * dt
    if abs(target - cur) <= step:
        return target
    return cur + step * (1 if target > cur else -1)


def _elbow(sh, w, upper, fore):
    """Bend the elbow so the upper arm and forearm keep their lengths. If the
    wrist is further than the arm is long (the mouse can ask for that), the
    elbow sits on the straight line."""
    d = math.dist(sh, w)
    if d < 1e-6:
        return (sh[0], sh[1] - upper, sh[2])
    u = tuple((b - a) / d for a, b in zip(sh, w))
    if d >= upper + fore:
        return tuple(a + c * upper for a, c in zip(sh, u))
    a = (upper * upper - fore * fore + d * d) / (2 * d)
    h = math.sqrt(max(0.0, upper * upper - a * a))
    down = (0.0, -1.0, 0.0)
    dot = sum(x * y for x, y in zip(down, u))
    perp = tuple(x - dot * y for x, y in zip(down, u))
    n = math.sqrt(sum(x * x for x in perp))
    perp = (0.0, 0.0, 1.0) if n < 1e-3 else tuple(x / n for x in perp)
    return tuple(s0 + a * c + h * q for s0, c, q in zip(sh, u, perp))


class Puppet:
    def __init__(self, scale=1.0, x=0.0, z=2.5, track_id=1):
        self.k = scale
        self.home_x, self.z, self.track_id = x, z, track_id
        self.lane = 0
        self.x = x
        self.squat = 0.0
        self.squat_key = False
        self.jump_t = None
        self.lean = 0.0
        self.lean_target = 0.0
        self.flap = None                 # (elapsed, duration)
        self.kick = {"left": None, "right": None}
        self.lunge = {"left": None, "right": None}
        self.mouth = None
        self.mouse_hand = "right"
        self.mouse = (200.0, 110.0)
        self.mouse_live = True           # False while joining: arms hang so they measure true
        self.keys = set()
        self.present = True
        self.t = 0.0

    # ---- pose ----------------------------------------------------------
    def step(self, dt):
        self.t += dt
        self.x = _ease(self.x, self.home_x + self.lane * 0.42 * self.k, dt, 2.2)
        self.squat = _ease(self.squat, 1.0 if self.squat_key else 0.0, dt, 4.0)
        self.lean = _ease(self.lean, self.lean_target, dt, 5.0)
        if self.jump_t is not None:
            self.jump_t += dt
            if self.jump_t > 0.53:
                self.jump_t = None
        if self.flap:
            el, d = self.flap
            el += dt
            self.flap = None if el > d + 0.35 else (el, d)
        for store in (self.kick, self.lunge):
            for s in store:
                if store[s] is not None:
                    store[s] += dt
                    if store[s] > 0.4:
                        store[s] = None
        if self.mouth is not None:
            self.mouth += dt
            if self.mouth > 0.45:
                self.mouth = None

    def body(self):
        k = self.k
        floor = -1.0
        shin, thigh, torso = 0.42 * k, 0.44 * k, 0.52 * k
        upper, fore = 0.30 * k, 0.27 * k
        arm, leg = upper + fore, shin + thigh
        jump = 0.0
        if self.jump_t is not None:
            t = self.jump_t
            jump = max(0.0, 2.6 * t - 4.9 * t * t) * k
        drop = self.squat * 0.42 * leg
        ankle_y = floor + 0.08 * k + jump
        hip_y = floor + 0.08 * k + leg - drop + jump
        x, z = self.x, self.z
        a = math.radians(self.lean * 28.0)
        sx, sy = math.sin(a), math.cos(a)

        def up(d, off=0.0):                       # a point d up the leaning torso
            return (x + sx * d + sy * off, hip_y + sy * d - sx * off, z)

        j = {}
        hw, sw = 0.11 * k, 0.19 * k
        j["l_hip"], j["r_hip"] = (x - hw, hip_y, z), (x + hw, hip_y, z)
        j["l_shoulder"], j["r_shoulder"] = up(torso, -sw), up(torso, sw)
        nose = up(torso + 0.18 * k)
        j["nose"] = (nose[0], nose[1], z - 0.08)
        for n, o in (("l_eye", -0.03), ("r_eye", 0.03), ("l_ear", -0.07), ("r_ear", 0.07)):
            p = up(torso + 0.21 * k, o * k)
            j[n] = (p[0], p[1], z - 0.05)
        for s, sign, side in (("l", -1, "left"), ("r", 1, "right")):
            ax, ay, az = x + sign * hw, ankle_y, z
            kt = self.kick[side]
            if kt is not None:
                ph = min(1.0, kt / 0.1) if kt < 0.1 else max(0.0, 1.0 - (kt - 0.1) / 0.25)
                ay += 0.30 * leg * ph
                az -= 0.55 * leg * ph
            j[s + "_ankle"] = (ax, ay, az)
            half = math.dist((ax, ay, az), (x + sign * hw, hip_y, z)) / 2
            bend = math.sqrt(max(0.0, (leg / 2) ** 2 - half ** 2))      # keeps the leg its length
            j[s + "_knee"] = (x + sign * hw, (ay + hip_y) / 2, (az + z) / 2 - bend)
        chest = up(torso)
        for s, sign, side in (("l", -1, "left"), ("r", 1, "right")):
            out, upv, reach = self._hand(side, sign, arm, hip_y, ankle_y, chest, j)
            w = (chest[0] + out * arm, chest[1] + upv * arm, j[s + "_shoulder"][2] - reach * arm)
            sh = j[s + "_shoulder"]
            j[s + "_wrist"] = w
            j[s + "_elbow"] = _elbow(sh, w, upper, fore)
        return Body(self.track_id, j, color=(60, 90, 160))

    def _hand(self, side, sign, arm, hip_y, ankle_y, chest, j):
        """Wrist against the chest in arm lengths: (out, up, toward camera)."""
        keys = self.keys
        out, upv, reach = sign * 0.38, -0.92, 0.05         # hanging
        if self.mouse_hand == side and self.mouse_live:
            out, upv = hand_from_pointer(*self.mouse)
            reach = 0.25
        if pygame.K_b in keys:
            out, upv = sign * 0.3, (ankle_y + 0.05 - chest[1]) / arm
        if pygame.K_g in keys:
            out, upv, reach = sign * 1.0, 0.0, 0.0
        if pygame.K_u in keys:
            out, upv, reach = sign * 0.19 * self.k / arm, 1.0, 0.0     # straight above the shoulders
        if pygame.K_v in keys and side == "right":
            out, upv, reach = 0.6 + 0.3 * math.sin(self.t * 2 * math.pi * 2.5), 0.45, 0.1
        if self.mouth is not None and side == "right":
            nose = j["nose"]
            out, upv, reach = (nose[0] - chest[0]) / arm, (nose[1] - 0.07 - chest[1]) / arm, 0.2
        if self.flap:
            el, d = self.flap
            ph = min(1.0, el / d)
            back = 0.0 if el < d + 0.05 else min(1.0, (el - d - 0.05) / 0.3)
            y_top, y_bot = 0.55, -0.55
            upv = y_top + (y_bot - y_top) * ph
            upv = upv + (-0.92 - upv) * back           # then drift back to hanging
            out, reach = sign * (0.8 + (0.38 - 0.8) * back), 0.0
        lt = self.lunge[side]
        if lt is not None:
            ph = min(1.0, lt / 0.12) if lt < 0.12 else max(0.0, 1.0 - (lt - 0.12) / 0.25)
            reach = 0.25 + 0.7 * ph
        return out, upv, reach

    # ---- keys ----------------------------------------------------------
    def key(self, key, down):
        (self.keys.add if down else self.keys.discard)(key)
        if key == pygame.K_DOWN:
            self.squat_key = down
        elif key in (pygame.K_q, pygame.K_e):
            q, e = pygame.K_q in self.keys, pygame.K_e in self.keys
            self.lean_target = (1.0 if e else 0.0) - (1.0 if q else 0.0)
        if not down:
            return
        if key == pygame.K_SPACE and self.jump_t is None:
            self.jump_t = 0.0
        elif key == pygame.K_LEFT:
            self.lane = max(-1, self.lane - 1)
        elif key == pygame.K_RIGHT:
            self.lane = min(1, self.lane + 1)
        elif key == pygame.K_a:
            self.kick["left"] = 0.0
        elif key == pygame.K_d:
            self.kick["right"] = 0.0
        elif key == pygame.K_f:
            self.flap = (0.0, 0.37)
        elif key == pygame.K_r:
            self.flap = (0.0, 0.21)
        elif key == pygame.K_x:
            self.lunge[self.mouse_hand] = 0.0
        elif key == pygame.K_m:
            self.mouth = 0.0
        elif key == pygame.K_TAB:
            self.mouse_hand = "left" if self.mouse_hand == "right" else "right"
        elif key == pygame.K_p:
            self.present = not self.present


class KeyboardSource(Source):
    name = "keyboard"

    def __init__(self, scale=1.0):
        self.puppet = Puppet(scale)
        self.last = None
        self.acc = 0.0

    def handle_event(self, e):
        if e.type == pygame.KEYDOWN:
            self.puppet.key(e.key, True)
        elif e.type == pygame.KEYUP:
            self.puppet.key(e.key, False)
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            self.puppet.lunge[self.puppet.mouse_hand] = 0.0

    def set_mouse(self, x, y):
        self.puppet.mouse = (x, y)

    def hint(self, lock_state):
        # A real arm cannot stretch; the mouse arm can. Keep it out of the
        # body measurement taken while the player is being registered.
        self.puppet.mouse_live = lock_state in ("active", "lost")

    def poll(self, now):
        if self.last is None:
            self.last = now
        self.acc += now - self.last
        self.last = now
        out = []
        step = 1.0 / RATE
        n = 0
        while self.acc >= step and n < 6:
            self.acc -= step
            n += 1
            self.puppet.step(step)
            t = now - self.acc
            out.append(BodiesFrame(t, [self.puppet.body()] if self.puppet.present else []))
        if n == 6:
            self.acc = 0.0
        return out
