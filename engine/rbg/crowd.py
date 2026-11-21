"""The crowd: everyone the camera sees who is not playing.

Bystanders have not registered, so nothing is known about them but what the
picture shows now. That is enough to let them cheer, wave and jump along, and
for a game to reward the player for it.
"""
import math
from .frames import LO_W, clamp, mid

SEEN_FOR = 0.5            # seconds in view before a body counts (a passer-by is not a fan)
GONE_AFTER = 0.6          # seconds unseen before a bystander is dropped
X_PER_M = 69.0            # lo units per metre sideways, the same as the see-through figures


class Bystander:
    """One person watching. x is where they stand on the 320-wide screen
    (mirrored, like the player), z their distance from the camera in metres."""

    def __init__(self, track_id):
        self.id = track_id
        self.x, self.z = LO_W / 2, 2.5
        self.hands_up = False
        self.cheer = 0.0           # 0..1, eased hands_up
        self.energy = 0.0          # 0..1, how much they move
        self.jumped = False        # True on the tick they left the ground
        self.age = 0.0
        self._seen = 0.0
        self._prev = {}
        self._rest_y = None
        self._air = False
        self._jump = False

    def feed(self, b, dt):
        j = b.joints
        hip = b.hip
        self.x, self.z = LO_W / 2 + hip[0] * X_PER_M, hip[2]
        head = j["nose"][1] if "nose" in j else b.chest[1] + 0.2
        self.hands_up = all(n in j and j[n][1] > head for n in ("l_wrist", "r_wrist"))
        size = max(0.2, math.dist(b.chest, hip))            # torso length, metres
        tot, n = 0.0, 0
        for name in ("l_wrist", "r_wrist", "l_ankle", "r_ankle"):
            p, q = j.get(name), self._prev.get(name)
            if p is None:
                continue
            self._prev[name] = p
            if q is not None and dt > 0:
                tot += math.hypot(p[0] - q[0], p[1] - q[1]) / dt / size
                n += 1
        if n and dt > 0:
            self.energy += (clamp(tot / n / 1.6) - self.energy) * clamp(dt / 0.6)
        # a jump: the hips rise well above where they usually are
        if self._rest_y is None:
            self._rest_y = hip[1]
        rise = (hip[1] - self._rest_y) / size
        if not self._air and rise > 0.22:
            self._air = self._jump = True
        elif self._air and rise < 0.08:
            self._air = False
        if not self._air and dt > 0:
            self._rest_y += (hip[1] - self._rest_y) * clamp(dt * 1.5)
        self._seen = 0.0
        self.age += dt


class Crowd:
    """Read it in a game as `inp.crowd`. With nobody watching every number is 0."""

    def __init__(self):
        self.people = []           # [Bystander], left to right on the screen
        self.count = 0
        self.cheer = 0.0           # 0..1: share of the crowd with both hands up, eased
        self.energy = 0.0          # 0..1: how lively the crowd is
        self.cheered = False       # True on the tick the crowd starts cheering (about half of them, hands up)
        self.jumps = 0             # bystander jumps this tick
        self._by_id = {}
        self._last_t = None
        self._cheering = False

    def feed(self, bf, players=()):
        """One camera frame. players: the track ids of registered players."""
        dt = 0.0 if self._last_t is None else max(0.0, min(0.5, bf.t - self._last_t))
        self._last_t = bf.t
        for b in bf.bodies:
            if b.track_id in players or not b.has("l_shoulder", "r_shoulder", "l_hip", "r_hip"):
                continue
            p = self._by_id.get(b.track_id)
            if p is None:
                p = self._by_id[b.track_id] = Bystander(b.track_id)
            p.feed(b, dt)
        for pid in players:
            self._by_id.pop(pid, None)

    def tick(self, dt):
        """Once per screen frame, after the camera frames were fed."""
        self.jumps = 0
        for pid, p in list(self._by_id.items()):
            p._seen += dt
            p.jumped, p._jump = p._jump, False
            p.cheer += ((1.0 if p.hands_up else 0.0) - p.cheer) * clamp(dt * 8)
            if p._seen > GONE_AFTER:
                del self._by_id[pid]
        self.people = sorted((p for p in self._by_id.values() if p.age >= SEEN_FOR),
                             key=lambda p: p.x)
        self.count = n = len(self.people)
        self.jumps = sum(1 for p in self.people if p.jumped)
        self.cheer = sum(p.cheer for p in self.people) / n if n else 0.0
        self.energy = sum(p.energy for p in self.people) / n if n else 0.0
        was = self._cheering
        self._cheering = self.cheer >= (0.25 if was else 0.4)
        self.cheered = self._cheering and not was

    def clear(self):
        self.__init__()
