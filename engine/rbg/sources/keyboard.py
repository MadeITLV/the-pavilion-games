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
        self.zlane = 0                   # W / S: a step toward the camera or back
        self.zoff = 0.0
        self.run_ph = None               # T held: running on the spot
        self.clap = None
        self.one_leg = 0.0               # Z held: left foot off the floor
        self.steer = 0.0                 # , and . held: hands on a wheel
        self.steer_on = 0.0

    # ---- pose ----------------------------------------------------------
    def step(self, dt):
        self.t += dt
        self.x = _ease(self.x, self.home_x + self.lane * 0.42 * self.k, dt, 2.2)
        self.squat = _ease(self.squat, 1.0 if self.squat_key else 0.0, dt, 4.0)
        self.lean = _ease(self.lean, self.lean_target, dt, 5.0)
        self.zoff = _ease(self.zoff, -self.zlane * 0.34 * self.k, dt, 2.0)
        keys = self.keys
        self.run_ph = (self.run_ph or 0.0) + dt * 3.2 if pygame.K_t in keys else None
        self.one_leg = _ease(self.one_leg, 1.0 if pygame.K_z in keys else 0.0, dt, 4.0)
        turn = (1.0 if pygame.K_PERIOD in keys else 0.0) - (1.0 if pygame.K_COMMA in keys else 0.0)
        self.steer_on = _ease(self.steer_on, 1.0 if turn else 0.0, dt, 2.0 if turn else 1.5)
        self.steer = _ease(self.steer, turn, dt, 5.0)
        if self.clap is not None:
            self.clap += dt
            if self.clap > 0.95:
                self.clap = None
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
        x, z = self.x, self.z + self.zoff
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
            if self.run_ph is not None:
                ay += 0.20 * leg * max(0.0, sign * -math.sin(math.pi * self.run_ph))
            if side == "left":
                ay += 0.25 * leg * self.one_leg
            j[s + "_ankle"] = (ax, ay, az)
            half = math.dist((ax, ay, az), (x + sign * hw, hip_y, z)) / 2
            bend = math.sqrt(max(0.0, (leg / 2) ** 2 - half ** 2))      # keeps the leg its length
            j[s + "_knee"] = (x + sign * hw, (ay + hip_y) / 2, (az + z) / 2 - bend)
        chest = up(torso)
        for s, sign, side in (("l", -1, "left"), ("r", 1, "right")):
            out, upv, reach = self._hand(side, sign, arm, hip_y, ankle_y, chest, j)
            w = (chest[0] + out * arm, chest[1] + upv * arm, j[s + "_shoulder"][2] - reach * arm)
            sh = j[s + "_shoulder"]
            if self.lunge[side] is not None:
                # An arm thrust at the camera cannot also stay far out to the side: the
                # hand comes in toward the shoulder, as it does in a camera picture.
                dz = abs(w[2] - sh[2])
                dxy = math.hypot(w[0] - sh[0], w[1] - sh[1])
                room = math.sqrt(max(0.0, arm * arm - dz * dz))
                if dxy > room and dxy > 1e-6:
                    q = room / dxy
                    w = (sh[0] + (w[0] - sh[0]) * q, sh[1] + (w[1] - sh[1]) * q, w[2])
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
        if pygame.K_h in keys and side == "right" or pygame.K_y in keys and side == "left":
            out, upv, reach = sign * 0.19 * self.k / arm, 1.0, 0.0     # one hand stretched high
        if self.steer_on > 0:
            b = self.steer_on
            so, su = sign * 0.45, 0.1 - sign * 0.3 * self.steer
            out, upv, reach = out + (so - out) * b, upv + (su - upv) * b, reach + (0.5 - reach) * b
        if self.clap is not None:
            c = self.clap
            if c < 0.25:                                # hands come up apart
                b = c / 0.25
                out, upv, reach = out + (sign * 0.55 - out) * b, upv + (-0.15 - upv) * b, 0.3
            elif c < 0.45:                              # and meet
                b = min(1.0, (c - 0.25) / 0.1)
                out, upv, reach = sign * (0.55 - 0.51 * b), -0.15, 0.3
            else:                                       # then fall back to the sides
                b = (c - 0.45) / 0.5
                out, upv, reach = sign * (0.04 + 0.34 * b), -0.15 - 0.77 * b, 0.3 - 0.25 * b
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
        elif key == pygame.K_w:
            self.zlane = min(1, self.zlane + 1)
        elif key == pygame.K_s:
            self.zlane = max(-1, self.zlane - 1)
        elif key == pygame.K_c:
            self.clap = 0.0


class KeyboardSource(Source):
    name = "keyboard"

    def __init__(self, scale=1.0):
        self.puppet = Puppet(scale)
        self.fan = None                  # O: a bystander beside the play area
        self.drive_fan = False           # F4: the keys and the mouse move the second puppet
        self.last = None
        self.acc = 0.0

    def handle_event(self, e):
        if e.type in (pygame.KEYDOWN, pygame.KEYUP) and e.key in (
                pygame.K_o, pygame.K_l, pygame.K_j, pygame.K_i, pygame.K_F4):
            self.fan_key(e.key, e.type == pygame.KEYDOWN)
            return
        p = self.fan if self.drive_fan and self.fan is not None else self.puppet
        if e.type == pygame.KEYDOWN:
            p.key(e.key, True)
        elif e.type == pygame.KEYUP:
            p.key(e.key, False)
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and p.mouse_hand:
            p.lunge[p.mouse_hand] = 0.0

    def fan_key(self, key, down):
        """O: a second person walks in beside the play area, or leaves. L (hold): they
        hold both hands up (a cheer, or the join pose). J: they jump. I: they step onto
        the play area to become player two, or back out. F4: the keys and the mouse
        move them instead of player one."""
        if key == pygame.K_o:
            if down:
                self.fan = None if self.fan else Puppet(0.9 * self.puppet.k, x=1.6, z=3.1, track_id=2)
                if self.fan:
                    self.fan.mouse_hand = None
                    self.fan.x = self.fan.home_x
                self.drive_fan = False
        elif key == pygame.K_F4:
            if down and self.fan is not None:
                self.drive_fan = not self.drive_fan
                live, idle = (self.fan, self.puppet) if self.drive_fan else (self.puppet, self.fan)
                for k in list(idle.keys):
                    idle.key(k, False)
                live.mouse_hand, idle.mouse_hand = "right", None
        elif key == pygame.K_i:
            if down and self.fan is not None:
                inside = self.fan.home_x < 1.3
                self.fan.home_x, self.fan.z = (1.6, 3.1) if inside else (0.85, 2.6)
        elif self.fan is not None:
            if key == pygame.K_l:
                self.fan.key(pygame.K_u, down)
            elif key == pygame.K_j and down:
                self.fan.key(pygame.K_SPACE, True)

    def set_mouse(self, x, y):
        (self.fan if self.drive_fan and self.fan is not None else self.puppet).mouse = (x, y)

    def hint(self, lock_state):
        # A real arm cannot stretch; the mouse arm can. Keep it out of the
        # body measurement taken while the player is being registered.
        self.puppet.mouse_live = lock_state in ("active", "lost")
        if self.fan is not None:
            self.fan.mouse_live = self.drive_fan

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
            bodies = [self.puppet.body()] if self.puppet.present else []
            if self.fan is not None:
                self.fan.step(step)
                bodies.append(self.fan.body())
            out.append(BodiesFrame(t, bodies))
        if n == 6:
            self.acc = 0.0
        return out
