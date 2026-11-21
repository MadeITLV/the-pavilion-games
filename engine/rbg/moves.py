"""The move library: small detectors that read player frames.

Each detector's update(frame, dt) returns (level, value, events).
level is 0..1, value is a signed or stepped reading, events is a list of dicts
with optional keys strength, side, x, y, x0, y0. Thresholds are fractions of
the player's own body, so they fit any size of player.
"""
import math
from .frames import clamp, dist, SIDES


class Move:
    """Base class. Subclass it in a game's moves.py for a custom detector."""
    default_on = 0.5
    params = {}

    def __init__(self, **kw):
        self.p = dict(self.params)
        unknown = set(kw) - set(self.p)
        if unknown:
            raise ValueError(f"{type(self).__name__}: unknown parameter(s) {sorted(unknown)}; "
                             f"known: {sorted(self.p)}")
        self.p.update(kw)
        self.reset()

    def reset(self):
        pass

    def update(self, f, dt):
        return 0.0, 0.0, []


def _fire(strength=1.0, side=None, **kw):
    return dict(kind="fire", strength=clamp(strength), side=side, **kw)


class Squat(Move):
    default_on = 0.45
    params = {"full": 0.40}

    def update(self, f, dt):
        lv = clamp(f.hip_drop / self.p["full"])
        return lv, lv, []


class Jump(Move):
    default_on = 0.3
    params = {"min_rise": 0.10, "need_feet": True}

    def reset(self):
        self.air = False
        self.prev = None

    def update(self, f, dt):
        rise = -f.hip_drop
        vy = 0.0 if self.prev is None or dt <= 0 else (rise - self.prev) / dt
        self.prev = rise
        feet = min(f.j("l_ankle")[1], f.j("r_ankle")[1]) - f.base.ankle_y
        feet_ok = (not self.p["need_feet"]) or feet > 0.03 * f.base.leg
        ev = []
        if not self.air and rise > self.p["min_rise"] and feet_ok:
            self.air = True
            ev.append(_fire(max(0.3, vy / 2.5)))
        elif self.air and rise < self.p["min_rise"] * 0.4:
            self.air = False
        lv = clamp(rise / 0.35)
        return lv, lv, ev


class Stand(Move):
    default_on = 0.5
    params = {"low": 0.25, "up": 0.10}

    def reset(self):
        self.was_low = False

    def update(self, f, dt):
        d = f.hip_drop / 0.40
        ev = []
        if d > self.p["low"]:
            self.was_low = True
        elif d < self.p["up"] and self.was_low:
            self.was_low = False
            ev.append(_fire())
        lv = clamp(1.0 - d / self.p["low"])
        return lv, lv, ev


class Lane(Move):
    default_on = 0.5
    params = {"step": 0.22}

    def reset(self):
        self.lane = 0

    def update(self, f, dt):
        pos = f.offset_x / self.p["step"]
        ev = []
        target = max(-1, min(1, round(pos)))
        # hysteresis: only switch once clearly past the boundary
        if target != self.lane and abs(pos - self.lane) > 0.65:
            self.lane = target
            ev.append(_fire(side="left" if target < 0 else "right" if target > 0 else None))
        return float(abs(self.lane)), float(self.lane), ev


class Lean(Move):
    default_on = 0.5
    params = {"full": 25.0}

    def update(self, f, dt):
        v = clamp(f.lean_deg / self.p["full"], -1.0, 1.0)
        return abs(v), v, []


class _HandSpeed:
    """Speed of a wrist against the chest, arm lengths per second."""

    def __init__(self):
        self.prev = {}

    def step(self, f, side, dt):
        h = f.hand(side)
        p = self.prev.get(side)
        self.prev[side] = h
        if p is None or dt <= 0:
            return (0.0, 0.0, 0.0), h, h
        return tuple((a - b) / dt for a, b in zip(h, p)), h, p


class Flap(Move):
    default_on = 0.5
    params = {"min_speed": 2.0}

    def reset(self):
        self.hs = _HandSpeed()
        self.peak = 0.0
        self.busy = 0.0
        self.rest = 0.0

    def update(self, f, dt):
        vl, _, _ = self.hs.step(f, "left", dt)
        vr, _, _ = self.hs.step(f, "right", dt)
        down = min(-vl[1], -vr[1])          # both wrists must be driving down
        ms = self.p["min_speed"]
        self.rest = max(0.0, self.rest - dt)
        ev = []
        if self.peak > 0:
            self.busy += dt
            if down > self.peak:
                self.peak = down
            if down < self.peak * 0.8 or self.busy > 0.12:
                ev.append(_fire(max(0.2, self.peak / (ms * 2.5))))
                self.peak = 0.0
                self.rest = 0.22
        elif self.rest <= 0 and down > ms:
            self.peak, self.busy = down, 0.0
        return 0.0, 0.0, ev


class ArmsOut(Move):
    default_on = 0.6
    params = {"reach": 0.7, "band": 0.3, "still": 1.5}

    def reset(self):
        self.hs = _HandSpeed()
        self.lv = 0.0

    def update(self, f, dt):
        ok = True
        for side, sign in (("left", -1), ("right", 1)):
            v, h, _ = self.hs.step(f, side, dt)
            speed = math.hypot(v[0], v[1])
            if not (h[0] * sign > self.p["reach"] and abs(h[1]) < self.p["band"]
                    and speed < self.p["still"]):
                ok = False
        k = clamp(dt * 12)
        self.lv += ((1.0 if ok else 0.0) - self.lv) * k
        return self.lv, self.lv, []


class Swing(Move):
    default_on = 0.5
    params = {"min_speed": 3.0}

    def reset(self):
        self.hs = _HandSpeed()
        self.live = {"left": False, "right": False}

    def update(self, f, dt):
        ms = self.p["min_speed"]
        best, ev = 0.0, []
        for side in ("left", "right"):
            v, h, p = self.hs.step(f, side, dt)
            speed = math.hypot(v[0], v[1])
            best = max(best, speed)
            if not self.live[side] and speed > ms:
                self.live[side] = True
                x, y = f.pointer_xy(side)
                # the path so far: where the hand was one frame ago
                from .frames import LO_W, LO_H, PTR_X_GAIN, PTR_Y_GAIN
                x0 = LO_W / 2 + p[0] * PTR_X_GAIN
                y0 = LO_H / 2 - p[1] * PTR_Y_GAIN
                ev.append(_fire(speed / (ms * 2), side, x=x, y=y, x0=x0, y0=y0))
            elif self.live[side] and speed < ms * 0.6:
                self.live[side] = False
        lv = clamp(best / (ms * 2))
        return lv, lv, ev


class Kick(Move):
    default_on = 0.5
    params = {"min_speed": 2.5, "min_lift": 0.06}

    def reset(self):
        self.prev = {}
        self.rest = {"left": 0.0, "right": 0.0}

    def update(self, f, dt):
        ev = []
        hip = f.hip
        for side, s in SIDES.items():
            a = f.j(s + "_ankle")
            rel = (a[0] - hip[0], a[1] - hip[1], a[2] - hip[2])
            p = self.prev.get(side)
            self.prev[side] = rel
            self.rest[side] = max(0.0, self.rest[side] - dt)
            if p is None or dt <= 0:
                continue
            speed = dist(rel, p) / dt / f.base.leg
            lift = (a[1] - f.base.ankle_y) / f.base.leg
            other = f.j(("r" if s == "l" else "l") + "_ankle")
            planted = (other[1] - f.base.ankle_y) / f.base.leg < self.p["min_lift"]
            if (self.rest[side] <= 0 and speed > self.p["min_speed"]
                    and lift > self.p["min_lift"] and planted):
                self.rest[side] = 0.4
                ev.append(_fire(speed / (self.p["min_speed"] * 2), side))
        return 0.0, 0.0, ev


class Lunge(Move):
    """A grab. Two ways to make one, and either fires:
    - a hand thrust toward the camera (needs a depth camera), or
    - a hand brought down fast that then stops, like a hand going into water. That one
      is seen from the side-on picture alone, so it works on any webcam."""
    default_on = 0.6
    params = {"min_reach": 0.55, "min_speed": 1.5,
              "down_speed": 2.0,      # arm lengths per second downward that start a grab
              "down_drop": 0.25,      # it must come down at least this far, in arm lengths
              "hang": -0.75,          # landing lower than this is an arm dropped to the side
              "wide": 0.6,            # both hands this far out to the sides: see below
              "glitch": 14.0}         # faster than any arm: the tracker jumped, not the hand

    def reset(self):
        self.hs = _HandSpeed()
        self.armed = {"left": True, "right": True}
        self.fast = {"left": 0.0, "right": 0.0}
        self.top = {}               # side -> (height where the dive began, its top speed)

    def update(self, f, dt):
        best, ev = 0.0, []
        now = {side: self.hs.step(f, side, dt) for side in ("left", "right")}
        ds = self.p["down_speed"]
        # both arms spread wide and coming down together is a flap, not a grab
        flap = all(-v[1] >= ds * 0.5 and abs(h[0]) > self.p["wide"] for v, h, _ in now.values())
        for side in ("left", "right"):
            v, h, p = now[side]
            reach = h[2]
            best = max(best, reach)
            fired = False
            # remember a recent burst toward the camera for a moment
            self.fast[side] = max(v[2], self.fast[side] - 12.0 * dt)
            if (self.armed[side] and reach > self.p["min_reach"]
                    and self.fast[side] > self.p["min_speed"]):
                self.armed[side] = False
                fired = True
                x, y = f.pointer_xy(side)
                ev.append(_fire(self.fast[side] / (self.p["min_speed"] * 3), side, x=x, y=y))
            elif not self.armed[side] and reach < self.p["min_reach"] * 0.6:
                self.armed[side] = True
            # the dive: down fast, then it lands
            down = -v[1]
            if flap or math.hypot(v[0], v[1]) > self.p["glitch"]:
                self.top.pop(side, None)
            elif side not in self.top:
                if down >= ds and down > abs(v[0]):
                    self.top[side] = (p[1], down)
            elif down < ds * 0.4:
                top, peak = self.top.pop(side)
                if top - h[1] >= self.p["down_drop"] and h[1] > self.p["hang"] and not fired:
                    x, y = f.pointer_xy(side)
                    ev.append(_fire(peak / (ds * 3), side, x=x, y=y))
            else:
                self.top[side] = (self.top[side][0], max(self.top[side][1], down))
        lv = clamp(best / 0.9)
        return lv, lv, ev


class HandToMouth(Move):
    default_on = 0.7
    params = {"near": 0.18, "far": 0.60}

    def reset(self):
        self.at = {"left": False, "right": False}

    def update(self, f, dt):
        best, ev = 0.0, []
        nose = f.j("nose")
        mouth = (nose[0], nose[1] - 0.04 * f.base.height, nose[2])
        for side, s in SIDES.items():
            w = f.j(s + "_wrist")
            # sideways and up only: depth at the face is unreliable
            d = math.hypot(w[0] - mouth[0], w[1] - mouth[1]) / f.base.arm
            lv = clamp(1.0 - (d - self.p["near"]) / (self.p["far"] - self.p["near"]))
            best = max(best, lv)
            if lv >= 0.7 and not self.at[side]:
                self.at[side] = True
                ev.append(_fire(1.0, side))
            elif lv < 0.45:
                self.at[side] = False
        return best, best, ev


class Wave(Move):
    default_on = 0.5
    params = {"min_speed": 0.8, "window": 0.9, "turns": 2}

    def reset(self):
        self.hs = _HandSpeed()
        self.sign = {"left": 0, "right": 0}
        self.turns = {"left": [], "right": []}
        self.on = {"left": False, "right": False}
        self.t = 0.0

    def update(self, f, dt):
        self.t += dt
        ev, any_on = [], False
        for side, s in SIDES.items():
            v, h, _ = self.hs.step(f, side, dt)
            raised = f.j(s + "_wrist")[1] > f.j(s + "_elbow")[1]
            sg = 0 if abs(v[0]) < self.p["min_speed"] else (1 if v[0] > 0 else -1)
            if sg and raised:
                if self.sign[side] and sg != self.sign[side]:
                    self.turns[side].append(self.t)
                self.sign[side] = sg
            self.turns[side] = [t for t in self.turns[side] if self.t - t < self.p["window"]]
            waving = raised and len(self.turns[side]) >= self.p["turns"]
            if waving and not self.on[side]:
                ev.append(_fire(1.0, side))
            self.on[side] = waving
            any_on = any_on or waving
        lv = 1.0 if any_on else 0.0
        return lv, lv, ev


class HandsUp(Move):
    default_on = 0.6
    params = {}

    def reset(self):
        self.lv = 0.0

    def update(self, f, dt):
        head = f.j("nose")[1]
        ok = f.j("l_wrist")[1] > head and f.j("r_wrist")[1] > head
        self.lv += ((1.0 if ok else 0.0) - self.lv) * clamp(dt * 12)
        return self.lv, self.lv, []


class HandsLow(Move):
    default_on = 0.6
    params = {"low": 0.30, "high": 0.60}

    def update(self, f, dt):
        hi = max(f.j("l_wrist")[1], f.j("r_wrist")[1])
        h = (hi - f.base.ankle_y) / f.base.leg
        lv = clamp((self.p["high"] - h) / (self.p["high"] - self.p["low"]))
        return lv, lv, []


class Run(Move):
    """Running on the spot. A lone lifted foot is not a run (it may be a kick):
    steps count from the second one, when the feet alternate."""
    default_on = 0.3
    params = {"min_lift": 0.10, "full": 4.0, "gap": 0.8}

    def reset(self):
        self.up = {"left": False, "right": False}
        self.last_side = None
        self.since = 9.0
        self.rate = 0.0

    def update(self, f, dt):
        self.since += dt
        ev = []
        lift = {side: (f.j(s + "_ankle")[1] - f.base.ankle_y) / f.base.leg for side, s in SIDES.items()}
        ml = self.p["min_lift"]
        for side in ("left", "right"):
            other = "right" if side == "left" else "left"
            if not self.up[side] and lift[side] > ml and lift[other] < ml:
                self.up[side] = True
                if self.last_side == other and self.since < self.p["gap"]:
                    self.rate = 1.0 / max(self.since, 0.08)
                    ev.append(_fire(self.rate / self.p["full"], side))
                self.last_side, self.since = side, 0.0
            elif self.up[side] and lift[side] < ml * 0.5:
                self.up[side] = False
        if self.since > self.p["gap"]:
            self.rate = 0.0
        lv = clamp(min(self.rate, 1.0 / max(self.since, 0.08)) / self.p["full"])
        return lv, lv, ev


class Clap(Move):
    """Both hands brought together quickly. Distances in shoulder widths."""
    default_on = 0.7
    params = {"near": 0.45, "far": 0.95, "min_speed": 1.2}

    def reset(self):
        self.prev = None
        self.fast = 0.0
        self.armed = False

    def update(self, f, dt):
        l, r = f.j("l_wrist"), f.j("r_wrist")
        d = math.hypot(l[0] - r[0], l[1] - r[1]) / f.base.shoulder_w
        closing = 0.0 if self.prev is None or dt <= 0 else (self.prev - d) / dt
        self.prev = d
        self.fast = max(closing, self.fast - 10.0 * dt)
        ev = []
        if d > self.p["far"]:
            self.armed = True
        elif self.armed and d < self.p["near"]:
            self.armed = False
            if self.fast > self.p["min_speed"]:
                xl, yl = f.pointer_xy("left")
                xr, yr = f.pointer_xy("right")
                ev.append(_fire(self.fast / (self.p["min_speed"] * 4), None,
                                x=(xl + xr) / 2, y=(yl + yr) / 2))
        lv = clamp(1.0 - (d - self.p["near"]) / (self.p["far"] - self.p["near"]))
        return lv, lv, ev


class OneLeg(Move):
    """Standing on one leg. value: -1 the left foot is up, 1 the right."""
    default_on = 0.6
    params = {"min_lift": 0.12}

    def reset(self):
        self.lv = 0.0
        self.side = 0

    def update(self, f, dt):
        ml = self.p["min_lift"]
        ll = (f.j("l_ankle")[1] - f.base.ankle_y) / f.base.leg
        rl = (f.j("r_ankle")[1] - f.base.ankle_y) / f.base.leg
        ok = (ll > ml) != (rl > ml) and min(ll, rl) < ml * 0.6
        if ok:
            self.side = -1 if ll > rl else 1
        self.lv += ((1.0 if ok else 0.0) - self.lv) * clamp(dt * 8)
        return self.lv, float(self.side) if self.lv > 0.3 else 0.0, []


class Reach(Move):
    """One hand stretched high above the head, as if to pick or ring something."""
    default_on = 0.7
    params = {"full": 0.45}

    def reset(self):
        self.at = {"left": False, "right": False}

    def update(self, f, dt):
        best, val, ev = 0.0, 0.0, []
        nose = f.j("nose")[1]
        for side, s in SIDES.items():
            lv = clamp((f.j(s + "_wrist")[1] - nose) / (self.p["full"] * f.base.arm))
            if lv > best:
                best, val = lv, (-1.0 if side == "left" else 1.0)
            if lv >= 0.7 and not self.at[side]:
                self.at[side] = True
                x, y = f.pointer_xy(side)
                ev.append(_fire(1.0, side, x=x, y=y))
            elif lv < 0.4:
                self.at[side] = False
        return best, val if best > 0.3 else 0.0, ev


class Step(Move):
    """A step toward the camera or back. value: 1 forward, 0 home, -1 back."""
    default_on = 0.5
    params = {"step": 0.18}

    def reset(self):
        self.pos = 0

    def update(self, f, dt):
        pos = -f.offset_z / self.p["step"]
        target = max(-1, min(1, round(pos)))
        ev = []
        if target != self.pos and abs(pos - self.pos) > 0.65:
            self.pos = target
            ev.append(_fire(1.0, None))
        return float(abs(self.pos)), float(self.pos), ev


def _motion(f, prev, dt, names):
    """Mean and fastest sideways-and-up speed of some joints, body heights per second."""
    tot, top, n = 0.0, 0.0, 0
    for name in names:
        p = f.joints.get(name)
        q = prev.get(name)
        if p is None:
            continue
        prev[name] = p
        if q is None or dt <= 0:
            continue
        v = math.hypot(p[0] - q[0], p[1] - q[1]) / dt / f.base.height
        tot, top, n = tot + v, max(top, v), n + 1
    return (tot / n if n else 0.0), top


_LIMBS = ("l_wrist", "r_wrist", "l_ankle", "r_ankle")
_MOVERS = ("l_wrist", "r_wrist", "l_ankle", "r_ankle", "l_hip", "r_hip", "nose")


class Still(Move):
    """1 while the whole body holds still: for statues and freeze games."""
    default_on = 0.6
    params = {"quiet": 0.10, "limit": 0.45}

    def reset(self):
        self.prev = {}
        self.speed = 1.0

    def update(self, f, dt):
        if dt > 0:
            _, top = _motion(f, self.prev, dt, _MOVERS)
            k = clamp(dt * (14.0 if top > self.speed else 5.0))    # quick to notice, slow to forgive
            self.speed += (top - self.speed) * k
        lv = clamp(1.0 - (self.speed - self.p["quiet"]) / (self.p["limit"] - self.p["quiet"]))
        return lv, lv, []


class Energy(Move):
    """How much the hands and feet are moving, 0 to 1, averaged over about a second."""
    default_on = 0.5
    params = {"full": 0.5, "smooth": 0.7}

    def reset(self):
        self.prev = {}
        self.lv = 0.0

    def update(self, f, dt):
        if dt > 0:
            mean, _ = _motion(f, self.prev, dt, _LIMBS)
            self.lv += (clamp(mean / self.p["full"]) - self.lv) * clamp(dt / self.p["smooth"])
        return self.lv, self.lv, []


class Steer(Move):
    """Both hands held up like a steering wheel. value: -1 hard left to 1 hard
    right (the right hand goes down to turn right). level is 0 with the hands down."""
    default_on = 0.3
    params = {"full": 40.0, "min_width": 0.6}

    def reset(self):
        self.v = 0.0

    def update(self, f, dt):
        l, r = f.j("l_wrist"), f.j("r_wrist")
        hip = f.hip[1]
        wide = (r[0] - l[0]) / f.base.shoulder_w
        target = 0.0
        if wide > self.p["min_width"] and l[1] > hip and r[1] > hip:
            ang = math.degrees(math.atan2(l[1] - r[1], r[0] - l[0]))
            target = clamp(ang / self.p["full"], -1.0, 1.0)
        self.v += (target - self.v) * clamp(dt * 14)
        return abs(self.v), self.v, []


LIBRARY = {
    "squat": Squat, "jump": Jump, "stand": Stand, "lane": Lane, "lean": Lean,
    "flap": Flap, "arms_out": ArmsOut, "swing": Swing, "kick": Kick,
    "lunge": Lunge, "hand_to_mouth": HandToMouth, "wave": Wave,
    "hands_up": HandsUp, "hands_low": HandsLow,
    "run": Run, "clap": Clap, "one_leg": OneLeg, "reach": Reach, "step": Step,
    "still": Still, "energy": Energy, "steer": Steer,
}
