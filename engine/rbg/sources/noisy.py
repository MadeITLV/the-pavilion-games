"""A stand-in for a real camera's faults, wrapped around any other source.

The keyboard puppet is perfect: every joint exactly where it should be, thirty
times a second, with no delay. A camera is none of that. NoisySource takes the
frames of another source (the puppet, a replay) and spoils them the way a pose
model on a depth camera does, so moves and games can be tried against a rough
picture with no camera on the desk:

    uv run engine/run.py --noise bad
    uv run engine/tools/movecheck.py

What it models, in the order a frame goes through it:
  fps       the camera's own frame rate (the puppet gives 30)
  drop      frames that never arrive, sometimes a few in a row
  jitter    every joint wobbles: a slow drift plus fresh noise each frame,
            in metres at 2.5 m and growing with the distance from the camera
  depth     limbs get extra noise toward and away from the camera
  flat      no depth, as with a webcam: every joint sits at the body's distance
  feet      False: the picture ends at the knees, there are no ankles at all
  spike     a wrist or an ankle jumps far off for one frame
  lose      a wrist or an ankle is not found for a moment; it keeps its last
            place for up to 0.25 s as the camera source does, then goes missing
  smooth    the same One Euro smoothing the camera source applies
  delay     seconds between the movement and the frame arriving

All randomness comes from `seed`, so a run repeats exactly.
"""
import collections
import math
import random

from . import Source
from ..frames import Body, BodiesFrame

PROFILES = {
    # a big pose model, good light, 30 frames a second
    "good": dict(fps=30, drop=0.01, jitter=0.005, depth=0.015, spike=0.0, lose=0.0, delay=0.06),
    # the usual: a mid-size model at 30 frames a second
    "normal": dict(fps=30, drop=0.04, jitter=0.010, depth=0.03, spike=0.002, lose=0.002, delay=0.09),
    # a small model on a slow computer, poor light, 15 frames a second
    "bad": dict(fps=15, drop=0.08, jitter=0.020, depth=0.05, spike=0.006, lose=0.006, delay=0.15),
    # an ordinary webcam: no depth at all. Every joint sits at the body's distance,
    # as the camera source places them when it has only a colour picture.
    "webcam": dict(fps=30, drop=0.04, jitter=0.010, depth=0.0, spike=0.002, lose=0.002, delay=0.09,
                   flat=True),
}
# the same webcam in a small room: the picture ends at the knees
PROFILES["room"] = dict(PROFILES["webcam"], feet=False)
for _p in PROFILES.values():
    _p.setdefault("flat", False)
    _p.setdefault("feet", True)
LIMB_ENDS = ("l_wrist", "r_wrist", "l_ankle", "r_ankle")
TRUNK = ("nose", "l_eye", "r_eye", "l_ear", "r_ear", "l_shoulder", "r_shoulder", "l_hip", "r_hip")
HOLD_S = 0.25


class _OneEuro:
    """The same filter as the camera source (kept apart so this file needs no camera)."""

    def __init__(self, min_cutoff=1.0, beta=1.5, d_cutoff=1.0):
        self.mc, self.beta, self.dc = min_cutoff, beta, d_cutoff
        self.x = self.dx = self.t = None

    @staticmethod
    def _alpha(cutoff, dt):
        return 1.0 / (1.0 + (1.0 / (2 * math.pi * cutoff)) / dt)

    def __call__(self, x, t):
        if self.x is None or t - self.t > 0.5:
            self.x, self.dx, self.t = x, 0.0, t
            return x
        dt = max(1e-3, t - self.t)
        self.dx += ((x - self.x) / dt - self.dx) * self._alpha(self.dc, dt)
        self.x += (x - self.x) * self._alpha(self.mc + self.beta * abs(self.dx), dt)
        self.t = t
        return self.x


class NoisySource(Source):
    def __init__(self, inner, profile="normal", seed=1, smooth=True, **over):
        if isinstance(profile, str):
            if profile not in PROFILES:
                raise ValueError(f"unknown noise profile {profile!r}; known: {sorted(PROFILES)}")
            profile = PROFILES[profile]
        self.p = dict(profile)
        unknown = set(over) - set(self.p)
        if unknown:
            raise ValueError(f"unknown noise setting(s) {sorted(unknown)}; known: {sorted(self.p)}")
        self.p.update(over)
        self.inner = inner
        self.name = f"{inner.name}+noise"
        self.rng = random.Random(seed)
        self.smooth = smooth
        self.queue = collections.deque()        # (time it arrives, frame)
        self.next_t = None                      # the camera's own next frame time
        self.burst = 0
        self.drift = {}                         # (track, joint) -> [dx, dy, dz]
        self.filters = {}
        self.held = {}                          # (track, joint) -> (t, point)
        self.lost = {}                          # (track, joint) -> lost until t
        self.stats = {"in": 0, "out": 0, "dropped": 0, "spikes": 0, "lost": 0}

    # the wrapped source keeps its own keys, mouse and hints
    def __getattr__(self, name):
        return getattr(self.inner, name)

    def handle_event(self, event):
        self.inner.handle_event(event)

    def set_mouse(self, x, y):
        self.inner.set_mouse(x, y)

    def hint(self, lock_state):
        self.inner.hint(lock_state)

    def debug_info(self):
        return self.inner.debug_info()

    def close(self):
        self.inner.close()

    # ---- the faults ----------------------------------------------------
    def _filter(self, key, val, t, **kw):
        f = self.filters.get(key)
        if f is None:
            f = self.filters[key] = _OneEuro(**kw)
        return f(val, t)

    def _spoil(self, body, t):
        p, rng = self.p, self.rng
        tid = body.track_id
        hip_z = body.hip[2] if body.has("l_hip", "r_hip") else 2.5
        k = max(0.4, hip_z / 2.5)                # the same pixel is more metres further away
        sig = p["jitter"] * k
        joints = {}
        for n, (x, y, z) in body.joints.items():
            if not p["feet"] and n.endswith("_ankle"):
                continue                                     # below the edge of the picture
            key = (tid, n)
            d = self.drift.setdefault(key, [0.0, 0.0, 0.0])
            # a slow wander (the model's own bias moves with the pose) plus fresh noise
            for i in range(3):
                d[i] = d[i] * 0.9 + rng.gauss(0.0, sig * 0.3)
            nx = x + d[0] + rng.gauss(0.0, sig * 0.7)
            ny = y + d[1] + rng.gauss(0.0, sig * 0.7)
            nz = z
            if p["flat"]:
                nz = hip_z
            elif n not in TRUNK:
                nz = z + d[2] * (p["depth"] / max(1e-6, p["jitter"])) + rng.gauss(0.0, p["depth"] * k * 0.7)
            if n in LIMB_ENDS:
                if p["spike"] and rng.random() < p["spike"]:
                    a = rng.uniform(0, 2 * math.pi)
                    r = rng.uniform(0.10, 0.35)
                    nx, ny = nx + math.cos(a) * r, ny + math.sin(a) * r
                    self.stats["spikes"] += 1
                if p["lose"] and key not in self.lost and rng.random() < p["lose"]:
                    self.lost[key] = t + rng.uniform(0.07, 0.5)
                    self.stats["lost"] += 1
                until = self.lost.get(key)
                if until is not None:
                    if t < until:
                        h = self.held.get(key)
                        if h is None or t - h[0] > HOLD_S:
                            continue                         # gone: the body is incomplete
                        joints[n] = h[1]
                        continue
                    del self.lost[key]
            if self.smooth and p["flat"]:
                nx = self._filter((tid, n, 0), nx, t)
                ny = self._filter((tid, n, 1), ny, t)
            elif self.smooth:
                nx = self._filter((tid, n, 0), nx, t)
                ny = self._filter((tid, n, 1), ny, t)
                nz = hip_z + self._filter((tid, n, 2), nz - hip_z, t, min_cutoff=0.7, beta=0.8)
            joints[n] = (nx, ny, nz)
            self.held[key] = (t, joints[n])
        return Body(tid, joints, dict(body.conf), body.color, body.raw)

    def poll(self, now):
        p, rng = self.p, self.rng
        step = 1.0 / p["fps"]
        for bf in self.inner.poll(now):
            self.stats["in"] += 1
            if self.next_t is None:
                self.next_t = bf.t
            if bf.t + 1e-6 < self.next_t:
                continue                                    # between two camera frames
            self.next_t = max(self.next_t + step, bf.t - step * 0.5)
            if self.burst > 0:
                self.burst -= 1
                self.stats["dropped"] += 1
                continue
            if rng.random() < p["drop"]:
                self.burst = rng.choice((0, 0, 0, 0, 1, 1, 2))
                self.stats["dropped"] += 1
                continue
            bodies = [self._spoil(b, bf.t) for b in bf.bodies]
            late = p["delay"] * rng.uniform(1.0, 1.3)
            self.queue.append((bf.t + late, BodiesFrame(bf.t + p["delay"], bodies)))
        out = []
        while self.queue and self.queue[0][0] <= now:
            out.append(self.queue.popleft()[1])
        self.stats["out"] += len(out)
        return out
