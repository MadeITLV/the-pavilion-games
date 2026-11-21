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
    """A jump, caught at take-off: the hips going up fast, a little above where
    they stand. Speed tells a jump from the bob of running on the spot (which
    lifts the hips as high as a small hop, but slowly) and fires two or three
    camera frames sooner than waiting for height. Standing up fast out of a squat
    is not a jump unless it really leaves the ground. Feet are never looked at:
    the knees must come up with the hips."""
    default_on = 0.3
    params = {"min_rise": 0.0,      # hips this far above standing, leg lengths
              "min_speed": 1.15,    # going up this fast, leg lengths a second
              "from_squat": 0.15,   # rising out of a squat: must clear this much instead
              "need_feet": True}    # kept by name: the knees must rise too

    def reset(self):
        self.air = False
        self.hist = []              # (time, rise) for the last 0.6 s
        self.t = 0.0
        self.rest = 0.0

    def update(self, f, dt):
        rise = -f.hip_drop
        self.t += dt
        self.rest = max(0.0, self.rest - dt)
        if dt <= 0 or dt > 0.15:        # the player was out of sight: where they reappear is not a leap
            self.hist = []
            self.rest = max(self.rest, 0.3)
        h = self.hist
        h.append((self.t, rise))
        while h and self.t - h[0][0] > 0.6:
            h.pop(0)
        # speed over two camera frames: one wobbling frame is not a take-off
        vy = 0.0
        if len(h) >= 3 and self.t - h[-3][0] > 0:
            vy = (rise - h[-3][1]) / (self.t - h[-3][0])
        low = min(r for _, r in h)
        need = self.p["from_squat"] if low < -0.25 else self.p["min_rise"]
        knees = min(f.knee_lift("left"), f.knee_lift("right"))
        knees_ok = (not self.p["need_feet"]) or knees > rise * 0.3 - 0.03
        ev = []
        if (not self.air and self.rest <= 0 and rise > need and vy > self.p["min_speed"] and knees_ok):
            self.air = True
            self.rest = 0.3
            ev.append(_fire(max(0.3, vy / 2.5)))
        elif self.air and rise < max(0.02, self.p["min_rise"] * 0.4) and self.rest <= 0:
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
        # once the pose is held, a wobble of the picture must not drop it
        ease = 1.0 if self.lv < 0.5 else 1.3
        for side, sign in (("left", -1), ("right", 1)):
            v, h, _ = self.hs.step(f, side, dt)
            speed = math.hypot(v[0], v[1])
            if not (h[0] * sign > self.p["reach"] / ease and abs(h[1]) < self.p["band"] * ease
                    and speed < self.p["still"] * ease * ease):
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
        self.pv = {"left": (0.0, 0.0), "right": (0.0, 0.0)}
        self.rest = {"left": 0.0, "right": 0.0}

    def update(self, f, dt):
        ms = self.p["min_speed"]
        best, ev = 0.0, []
        for side in ("left", "right"):
            v, h, p = self.hs.step(f, side, dt)
            speed = math.hypot(v[0], v[1])
            pv = self.pv[side]
            self.pv[side] = (v[0], v[1])
            self.rest[side] = max(0.0, self.rest[side] - dt)
            # A real swing keeps going: the frame before was already moving the same
            # way. A wrist the camera misplaces for one frame jumps out and back.
            going = v[0] * pv[0] + v[1] * pv[1] > 0 and math.hypot(*pv) > ms * 0.35
            if going:
                best = max(best, speed)
            if not self.live[side] and speed > ms and going and self.rest[side] <= 0:
                self.live[side] = True
                self.rest[side] = 0.2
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


def _flat(f):
    """True when the body has no depth of its own (a webcam)."""
    return f.flat


class Kick(Move):
    """A kick, read from the knee: it comes up or forward fast while the other
    knee stays down. The foot itself is never looked at (it is often out of the
    picture), so a sharp knee lift is a kick too. Speeds and heights are given
    for the foot, as before; a knee travels about half as far. With no depth (a
    webcam) a kick straight at the camera shows only its rise, so less speed is
    asked for."""
    default_on = 0.5
    params = {"min_speed": 2.5, "min_lift": 0.06, "flat_speed": 0.6}

    def reset(self):
        self.prev = {}
        self.pv = {}
        self.rest = {"left": 0.0, "right": 0.0}
        self.down = {"left": 9.0, "right": 9.0}     # seconds since that knee was last up

    def update(self, f, dt):
        ev = []
        hip = f.hip
        ms = 0.5 * self.p["min_speed"] * (self.p["flat_speed"] if _flat(f) else 1.0)
        ml = 0.5 * self.p["min_lift"]
        for side in SIDES:
            self.down[side] = 0.0 if f.knee_lift(side) >= ml else self.down[side] + max(0.0, dt)
        for side, s in SIDES.items():
            a = f.j(s + "_knee")
            rel = (a[0] - hip[0], a[1] - hip[1], a[2] - hip[2])
            p = self.prev.get(side)
            self.prev[side] = rel
            self.rest[side] = max(0.0, self.rest[side] - dt)
            if p is None or dt <= 0:
                continue
            v = tuple((x - y) / dt / f.base.leg for x, y in zip(rel, p))
            pv = self.pv.get(side, (0.0, 0.0, 0.0))
            self.pv[side] = v
            speed = math.sqrt(sum(x * x for x in v))
            # the frame before was already going the same way: not one misplaced knee
            going = sum(x * y for x, y in zip(v, pv)) > 0 and math.sqrt(sum(x * x for x in pv)) > ms * 0.3
            lift = f.knee_lift(side)
            # the other knee is down and has been for a while: a running step is not a kick
            planted = self.down["right" if side == "left" else "left"] > 0.45
            if self.rest[side] <= 0 and speed > ms and going and lift > ml and planted:
                self.rest[side] = 0.4
                ev.append(_fire(speed / (ms * 2), side))
        return 0.0, 0.0, ev


class Lunge(Move):
    """A grab. Three ways to make one, and any of them fires:
    - a hand thrust toward the camera, read from the wrist's own distance (depth camera);
    - the same thrust with no depth (a webcam): the arm is seen getting shorter, because
      an arm that points at the camera covers little of the picture;
    - a hand brought down fast that then stops, like a hand going into water. That one
      is seen from the side-on picture alone.
    A thrust's x, y is where the hand was aiming when it began (a hand thrust at the
    camera drifts toward the shoulder in the picture); a dive's is where it landed."""
    default_on = 0.6
    params = {"min_reach": 0.55, "min_speed": 1.5,
              "flat_rise": 0.3,       # no depth: the arm must shorten this much in 0.3 s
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
        self.short = {"left": 0.0, "right": 0.0}
        self.hist = {"left": [], "right": []}       # (time, reach, pointer) for the last 0.3 s
        self.rest = {"left": 0.0, "right": 0.0}     # one grab at a time: the arm coming back is not another
        self.t = 0.0

    def _short(self, f, s):
        """How far toward the camera the arm must point, from how short it looks.
        Both halves of the arm must look short: a folded arm with only the elbow
        toward the camera (a hand at the face) is not a thrust."""
        sh, el, wr = f.j(s + "_shoulder"), f.j(s + "_elbow"), f.j(s + "_wrist")
        out = 1.0
        for a, b, share in ((sh, el, 0.53), (el, wr, 0.47)):
            seen = math.hypot(b[0] - a[0], b[1] - a[1]) / (f.base.arm * share)
            out = min(out, math.sqrt(max(0.0, 1.0 - min(1.0, seen) ** 2)))
        return out

    def update(self, f, dt):
        self.t += dt
        best, ev = 0.0, []
        flat = _flat(f)
        now = {side: self.hs.step(f, side, dt) for side in ("left", "right")}
        ds = self.p["down_speed"]
        # both arms spread wide and coming down together is a flap, not a grab
        flap = all(-v[1] >= ds * 0.5 and abs(h[0]) > self.p["wide"] for v, h, _ in now.values())
        for side, s in SIDES.items():
            v, h, p = now[side]
            if flat:
                # steadied a little: a short-looking arm is a noisy reading
                self.short[side] += (self._short(f, s) - self.short[side]) * clamp(dt * 14)
                reach = self.short[side]
            else:
                reach = h[2]
            best = max(best, reach)
            fired = False
            self.rest[side] = max(0.0, self.rest[side] - dt)
            hist = self.hist[side]
            hist.append((self.t, reach, f.pointer_xy(side)))
            while hist and self.t - hist[0][0] > 0.3:
                hist.pop(0)
            start = min(hist, key=lambda r: r[1])
            if flat:
                thrust = reach - start[1] > self.p["flat_rise"]
                power = (reach - start[1]) / max(0.05, self.t - start[0])
            else:
                # remember a recent burst toward the camera for a moment
                self.fast[side] = max(v[2], self.fast[side] - 12.0 * dt)
                thrust = self.fast[side] > self.p["min_speed"]
                power = self.fast[side]
            if self.armed[side] and reach > self.p["min_reach"] and thrust and self.rest[side] <= 0:
                self.armed[side] = False
                fired = True
                self.rest[side] = 0.5
                x, y = start[2]
                ev.append(_fire(power / (self.p["min_speed"] * 3), side, x=x, y=y))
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
                if (top - h[1] >= self.p["down_drop"] and h[1] > self.p["hang"] and not fired
                        and self.rest[side] <= 0):
                    self.rest[side] = 0.3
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
    """A raised hand going side to side. A turn counts when the hand has come
    back `min_swing` arm lengths from where it last turned, so the small wobble
    of a camera picture is not a wave and a slow, wide wave still is."""
    default_on = 0.5
    params = {"min_swing": 0.12, "window": 0.9, "turns": 2, "min_speed": 0.8}

    def reset(self):
        self.dir = {"left": 0, "right": 0}
        self.ext = {"left": None, "right": None}
        self.turns = {"left": [], "right": []}
        self.on = {"left": False, "right": False}
        self.t = 0.0

    def update(self, f, dt):
        self.t += dt
        ev, any_on = [], False
        sw = self.p["min_swing"]
        for side, s in SIDES.items():
            x = f.hand(side)[0]
            up = (f.j(s + "_wrist")[1] - f.j(s + "_elbow")[1]) / f.base.arm
            raised = up > (-0.08 if self.on[side] else 0.0)
            if not raised or self.ext[side] is None:
                self.dir[side], self.ext[side] = 0, x
                if not raised:
                    self.turns[side] = []
            else:
                d, e = self.dir[side], self.ext[side]
                if d == 0:
                    if abs(x - e) > sw:
                        self.dir[side], self.ext[side] = (1 if x > e else -1), x
                elif (x - e) * d > 0:
                    self.ext[side] = x                       # still going the same way
                elif (e - x) * d > sw:
                    self.dir[side], self.ext[side] = -d, x   # came back far enough: a turn
                    self.turns[side].append(self.t)
            self.turns[side] = [t for t in self.turns[side] if self.t - t < self.p["window"]]
            need = 1 if self.on[side] else self.p["turns"]
            waving = raised and len(self.turns[side]) >= need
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
    """Both hands down at the knees or lower (the knees are the lowest thing the
    camera is sure to see). Heights are leg lengths above the floor: the knees are
    at about 0.5, hands hanging by a standing body at about 0.85."""
    default_on = 0.6
    params = {"low": 0.50, "high": 0.78}

    def update(self, f, dt):
        hi = max(f.j("l_wrist")[1], f.j("r_wrist")[1])
        h = (hi - f.base.ankle_y) / f.base.leg
        lv = clamp((self.p["high"] - h) / (self.p["high"] - self.p["low"]))
        return lv, lv, []


class Run(Move):
    """Running on the spot, read two ways, and either counts a step:
    - the knees come up in turn (marching, high knees);
    - the hips bob, once a step (a light jog whose knees barely rise, or whose
      knees the camera cannot follow).
    A lone step is not a run (it may be a kick or a jump): steps count from the
    second one. Feet are never looked at. min_lift is given for the foot, as
    before; a knee rises about half as far."""
    default_on = 0.3
    params = {"min_lift": 0.08, "full": 4.0, "gap": 0.8, "bob": 0.02}

    def reset(self):
        self.up = {"left": False, "right": False}
        self.last_side = None
        self.since = 9.0
        self.rate = 0.0
        self.mean = None            # the hips' slow average height, leg lengths
        self.down = False           # the hips were below it since the last bob

    def _step(self, side, ev):
        if self.since < 0.18:       # the same step, seen both ways
            return
        if self.since < self.p["gap"]:
            self.rate = 1.0 / max(self.since, 0.08)
            ev.append(_fire(self.rate / self.p["full"], side))
        self.last_side, self.since = side, 0.0

    def update(self, f, dt):
        self.since += dt
        ev = []
        lift = {side: f.knee_lift(side) for side in SIDES}
        ml = 0.5 * self.p["min_lift"]
        for side in ("left", "right"):
            other = "right" if side == "left" else "left"
            # this knee clearly higher than the other: a jump lifts both and is not a step
            if not self.up[side] and lift[side] > ml and lift[side] - lift[other] > ml * 0.6:
                self.up[side] = True
                if self.last_side != side:
                    self._step(side, ev)
            elif self.up[side] and lift[side] < ml * 0.6:
                self.up[side] = False
        # the bob: the hips cross their own slow average going up, having been under it
        rise = -f.hip_drop
        if self.mean is None or dt <= 0 or dt > 0.15:
            self.mean, self.down = rise, False
        else:
            self.mean += (rise - self.mean) * clamp(dt * 3.0)
            off = rise - self.mean
            if off < -self.p["bob"]:
                self.down = True
            elif off > self.p["bob"] and self.down and abs(off) < 0.15:
                self.down = False
                self._step("right" if self.last_side == "left" else "left", ev)
        if self.since > self.p["gap"]:
            self.rate = 0.0
        lv = clamp(min(self.rate, 1.0 / max(self.since, 0.08)) / self.p["full"])
        return lv, lv, ev


class Clap(Move):
    """Both hands brought together quickly. Distances in shoulder widths.

    A camera sees wrists, not palms, and in a clap the wrists stay a hand apart;
    a quick clap also opens only a little before the next one. So the hands need
    to come within `near`, closing faster than `min_speed`, and the next clap is
    ready once they have opened by `open` from where they met (or past `far`)."""
    default_on = 0.7
    params = {"near": 0.62, "far": 0.95, "open": 0.22, "min_speed": 0.9, "touch": 0.45}

    def reset(self):
        self.prev = None
        self.fast = 0.0
        self.armed = False
        self.was = 0.0
        self.low = 9.0              # the closest the hands have been since they last met

    def update(self, f, dt):
        l, r = f.j("l_wrist"), f.j("r_wrist")
        d = math.hypot(l[0] - r[0], l[1] - r[1]) / f.base.shoulder_w
        closing = 0.0 if self.prev is None or dt <= 0 else (self.prev - d) / dt
        self.prev = d
        going = closing > 0 and self.was > 0        # two frames running: not one misplaced wrist
        self.was = closing
        self.fast = max(closing, self.fast - 10.0 * dt)
        ev = []
        if not self.armed:
            self.low = min(self.low, d)
            if d > self.p["far"] or d > self.low + self.p["open"]:
                self.armed = True
        elif d < self.p["near"] and going:       # still coming together, not on the way out
            self.armed = False
            self.low = d
            if self.fast > self.p["min_speed"]:
                xl, yl = f.pointer_xy("left")
                xr, yr = f.pointer_xy("right")
                ev.append(_fire(self.fast / (self.p["min_speed"] * 4), None,
                                x=(xl + xr) / 2, y=(yl + yr) / 2))
        # the level is how close the hands are, full at `touch`: unchanged by the easier clap
        lv = clamp(1.0 - (d - self.p["touch"]) / (self.p["far"] - self.p["touch"]))
        return lv, lv, ev


class OneLeg(Move):
    """Standing on one leg, read from the knees: one is raised, the other is not.
    value: -1 the left leg is up, 1 the right. min_lift is given for the foot; a
    knee rises about half as far."""
    default_on = 0.6
    params = {"min_lift": 0.12}

    def reset(self):
        self.lv = 0.0
        self.side = 0

    def update(self, f, dt):
        ml = 0.5 * self.p["min_lift"]
        ll, rl = f.knee_lift("left"), f.knee_lift("right")
        ok = (ll > ml) != (rl > ml) and max(ll, rl) - min(ll, rl) > ml * 0.6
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
    """1 while the whole body holds still: for statues and freeze games.
    Each joint is first taken as the middle of its last three places, and speed
    is measured over about a seventh of a second, so a camera's frame-to-frame
    wobble and one misplaced wrist do not read as moving."""
    default_on = 0.6
    params = {"quiet": 0.10, "limit": 0.45, "over": 0.15}

    def reset(self):
        self.raw = []               # the last three frames' joints
        self.hist = []              # (time, {joint: steadied point})
        self.t = 0.0
        self.speed = 1.0

    def update(self, f, dt):
        if dt > 0:
            self.t += dt
            self.raw = (self.raw + [{n: f.joints[n] for n in _MOVERS if n in f.joints}])[-3:]
            now = {}
            for n, p in self.raw[-1].items():
                pts = [r[n] for r in self.raw if n in r]
                now[n] = p if len(pts) < 3 else (sorted(q[0] for q in pts)[1], sorted(q[1] for q in pts)[1])
            self.hist.append((self.t, now))
            while len(self.hist) > 2 and self.t - self.hist[1][0] >= self.p["over"]:
                self.hist.pop(0)
            t0, then = self.hist[0]
            span = self.t - t0
            if span > 0:
                top = max((math.hypot(p[0] - then[n][0], p[1] - then[n][1]) / span / f.base.height
                           for n, p in now.items() if n in then), default=0.0)
                k = clamp(dt * (9.0 if top > self.speed else 5.0))    # quick to notice, slow to forgive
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
    right (the right hand goes down to turn right). level is 0 with the hands down.
    The hands must be clearly above the hips: hanging arms end right at hip height."""
    default_on = 0.3
    params = {"full": 40.0, "min_width": 0.6, "min_up": 0.25}

    def reset(self):
        self.v = 0.0
        self.held = False

    def update(self, f, dt):
        l, r = f.j("l_wrist"), f.j("r_wrist")
        need = f.hip[1] + self.p["min_up"] * f.base.torso * (0.4 if self.held else 1.0)
        wide = (r[0] - l[0]) / f.base.shoulder_w
        target = 0.0
        self.held = wide > self.p["min_width"] * (0.8 if self.held else 1.0) and l[1] > need and r[1] > need
        if self.held:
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
