"""Player lock: turns 'every body in view' into 'the registered player'.

A person registers by standing in the floor zone with both hands above the
head. The lock then follows that one body and ignores everyone else. There is
one lock per player slot; each is told which bodies the other has taken.
"""
import math

from .frames import Baseline, PlayerFrame, measures, MEASURE_KEYS, mid

IDLE, ENROLLING, ACTIVE, LOST = "idle", "enrolling", "active", "lost"

ZONE = dict(half_width=0.9, z_min=1.4, z_max=3.8)
ZONE2_HALF_WIDTH = 1.3   # the second player may stand further out to the side
HOLD = 1.5              # seconds of join pose
BRIDGE = 0.5            # a gap this short is not shown as lost
RELEASE = 10.0          # seconds away before the slot is freed
TOL = dict(height=0.035, shoulder_w=0.035, torso=0.035, leg=0.04, arm=0.035)


# A webcam has no depth: the camera source takes every torso to be half a metre long
# and scales the body to fit, so a child measures as tall as an adult. A head barely
# grows after the age of five, so the width of the head against the body gives the
# real size back: ear to ear is about 14.5 cm on anyone.
HEAD_M = 0.145
EYES_M = 0.062


def head_scale(body):
    """How many times too big a body with no depth has been made: 1.0 for an adult,
    about 1.4 for a small child. None if it cannot be told (depth, or no head seen)."""
    j = body.joints
    if not ("l_hip" in j and "r_hip" in j):
        return None
    z = body.hip[2]
    if any(abs(p[2] - z) >= 1e-3 for p in j.values()):
        return None
    if "l_ear" in j and "r_ear" in j:
        return abs(j["l_ear"][0] - j["r_ear"][0]) / HEAD_M
    if "l_eye" in j and "r_eye" in j:
        return abs(j["l_eye"][0] - j["r_eye"][0]) / EYES_M
    return None


def place(body):
    """Where a body stands: (x, z) in real metres. A webcam puts a child too far
    away and too far out, by as much as it makes them too big; this takes it back.
    A head turned aside only looks narrower, so nobody is ever moved further off."""
    x, _, z = body.hip
    k = head_scale(body)
    if k is not None and k > 1.0:
        k = min(k, 1.6)
        x, z = x / k, z / k
    return x, z


def true_height(bodies, height):
    """The real standing height in metres. bodies: the frames gathered while joining;
    height: what they measured. Bodies with depth are already true to size."""
    if not bodies:
        return height
    b0 = bodies[0]
    z = b0.hip[2]
    if any(abs(p[2] - z) >= 1e-3 for p in b0.joints.values()):
        return height
    wide = [k for k in (head_scale(b) for b in bodies) if k is not None]
    if len(wide) < 3:
        return height
    # a head turned aside looks narrower, never wider: trust the wide readings
    wide.sort()
    k = wide[min(len(wide) - 1, int(len(wide) * 0.8))]
    if k <= 0:
        return height
    return height * max(0.5, min(1.15, 1.0 / k))


# Mid-game a body is squatting, reaching or pointing at the camera, so only the
# parts that keep their length in any pose are compared when finding it again.
POSE_FREE = ("shoulder_w", "torso", "leg")


def signature_distance(a, b, keys=MEASURE_KEYS, slack=1.0):
    """0 is identical; under 1.0 counts as the same body."""
    s = sum(((a[k] - b[k]) / (TOL[k] * slack)) ** 2 for k in keys)
    return (s / len(keys)) ** 0.5


def color_distance(a, b):
    if not a or not b:
        return None
    return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5 / 441.7


def with_hands(body):
    """Hands raised to join often leave the top of a webcam's picture, and a body
    without wrists could not join at all. A missing wrist is put where a straight
    arm would have it, beyond the elbow, with confidence 0."""
    j = body.joints
    todo = [s for s in ("l", "r") if s + "_wrist" not in j and s + "_elbow" in j and s + "_shoulder" in j]
    if not todo:
        return body
    joints, conf = dict(j), dict(body.conf)
    for s in todo:
        sh, el = j[s + "_shoulder"], j[s + "_elbow"]
        joints[s + "_wrist"] = tuple(e + (e - a) * 0.9 for a, e in zip(sh, el))
        conf[s + "_wrist"] = 0.0
    return type(body)(body.track_id, joints, conf, body.color, body.raw)


def with_feet(body):
    """Feet are often out of the picture (a small room, a camera on a desk), and
    nothing in the engine may need them. A missing ankle is put straight below
    its knee, a shin's length down, with confidence 0, so the body still has a
    floor to stand on and a height. Knees are never made up."""
    j = body.joints
    todo = [s for s in ("l", "r") if s + "_ankle" not in j and s + "_knee" in j and s + "_hip" in j]
    if not todo:
        return body
    joints, conf = dict(j), dict(body.conf)
    for s in todo:
        hip, knee = j[s + "_hip"], j[s + "_knee"]
        other = j.get(("r" if s == "l" else "l") + "_ankle")
        okn = j.get(("r" if s == "l" else "l") + "_knee")
        # the other leg's shin if it is seen, else a shin as long as this thigh nearly is
        shin = (math.dist(okn, other) if other and okn else 0.95 * math.dist(hip, knee))
        joints[s + "_ankle"] = (knee[0], knee[1] - shin, knee[2])
        conf[s + "_ankle"] = 0.0
    return type(body)(body.track_id, joints, conf, body.color, body.raw)


def whole(body):
    """A body as the lock takes it: missing wrists and ankles filled in."""
    return with_feet(with_hands(body))


def in_zone(body, zone=ZONE, x_min=None, x_max=None):
    x, z = place(body)
    lo = -zone["half_width"] if x_min is None else x_min
    hi = zone["half_width"] if x_max is None else x_max
    return lo <= x <= hi and zone["z_min"] <= z <= zone["z_max"]


def join_pose(body):
    j = body.joints
    return j["l_wrist"][1] > j["nose"][1] and j["r_wrist"][1] > j["nose"][1]


class PlayerLock:
    def __init__(self, slot=0, auto=False, x_min=None, x_max=None):
        self.slot, self.auto = slot, auto
        self.x_min, self.x_max = x_min, x_max
        self.state = IDLE
        self.events = []            # "registered", "lost", "reacquired", "released"
        self.reset()

    def reset(self):
        self.state = IDLE
        self.track_id = None
        self.base = None
        self.measures = None
        self.height = None          # real standing height, metres (see true_height)
        self.color = None
        self.progress = 0.0
        self._acc = []
        self._drop = 0.0
        self._last_pos = None
        self._last_body = None
        self._last_t = None
        self._gone = 0.0

    def release(self):
        if self.state in (ACTIVE, LOST):
            self.events.append("released")
        self.reset()

    @property
    def away(self):
        """Seconds the player has been missing (0 while seen)."""
        return self._gone

    def update(self, bf, taken=(), open=True):
        """Feed one BodiesFrame. Returns a PlayerFrame while the player is seen.
        taken: track ids that belong to other players and are never ours.
        open=False: do not start registering anybody new (the slot is closed)."""
        dt = 0.0 if self._last_t is None else max(0.0, min(0.5, bf.t - self._last_t))
        self._last_t = bf.t
        bodies = [b for b in (self._mend(whole(b)) for b in bf.bodies)
                  if b.complete and b.track_id not in taken]
        if self.state == IDLE:
            if not open:
                return None
            for b in bodies:
                if in_zone(b, x_min=self.x_min, x_max=self.x_max) and (self.auto or join_pose(b)):
                    self.state, self.track_id = ENROLLING, b.track_id
                    self._acc, self.progress, self._drop = [], 0.0, 0.0
                    break
            return None
        if self.state == ENROLLING:
            b = next((b for b in bodies if b.track_id == self.track_id), None)
            ok = b is not None and in_zone(b, x_min=self.x_min, x_max=self.x_max) \
                and (self.auto or join_pose(b))
            if not ok:
                self._drop += dt
                if self._drop > 0.3:
                    self.reset()
                return None
            self._drop = 0.0
            self._acc.append(b)
            self.progress += dt / (0.2 if self.auto else HOLD)
            if self.progress >= 1.0:
                self._finish_enrol()
                return PlayerFrame(bf.t, self.slot, b, self.base)
            return None
        # ACTIVE or LOST: find our body
        b = self._find(bodies, dt)
        if b is not None:
            if self.state == LOST:
                self.events.append("reacquired")
            self.state, self._gone = ACTIVE, 0.0
            self.track_id = b.track_id
            self._last_pos = b.hip
            self._last_body = b
            if b.color:
                self.color = b.color
            return PlayerFrame(bf.t, self.slot, b, self.base)
        self._gone += dt
        if self.state == ACTIVE and self._gone > BRIDGE:
            self.state = LOST
            self.events.append("lost")
        if self._gone > RELEASE:
            self.release()
        return None

    def _mend(self, b):
        """Our own player with a hand or a foot the camera cannot find just now (behind
        the body, out of the picture) is still our player. The missing joints keep
        their last place against the hips, marked with confidence 0, so the game goes
        on reading the rest of the body instead of losing the player."""
        last = self._last_body
        if (self.state != ACTIVE or last is None or b.track_id != self.track_id or b.complete
                or not b.has("l_shoulder", "r_shoulder", "l_hip", "r_hip")):
            return b
        h0, h1 = last.hip, b.hip
        joints, conf = dict(b.joints), dict(b.conf)
        for n, p in last.joints.items():
            if n not in joints:
                joints[n] = (p[0] + h1[0] - h0[0], p[1] + h1[1] - h0[1], p[2] + h1[2] - h0[2])
                conf[n] = 0.0
        return type(b)(b.track_id, joints, conf, b.color, b.raw)

    def _finish_enrol(self):
        n = len(self._acc)
        ms = [measures(b) for b in self._acc]
        self.measures = {k: sum(m[k] for m in ms) / n for k in MEASURE_KEYS}
        hips = [b.hip for b in self._acc]
        ank = [mid(b.joints["l_ankle"], b.joints["r_ankle"])[1] for b in self._acc]
        knee = [mid(b.joints["l_knee"], b.joints["r_knee"])[1] for b in self._acc]
        m = self.measures
        self.base = Baseline(
            hip_y=sum(h[1] for h in hips) / n, ankle_y=sum(ank) / n,
            height=m["height"], leg=m["leg"], torso=m["torso"],
            shoulder_w=m["shoulder_w"], arm=m["arm"],
            spot_x=sum(h[0] for h in hips) / n, spot_z=sum(h[2] for h in hips) / n,
            knee_y=sum(knee) / n)
        last = self._acc[-1]
        self.height = true_height(self._acc, m["height"])
        self.color = last.color
        self._last_pos = last.hip
        self._last_body = last
        self._acc = []
        self.state, self.progress, self._gone = ACTIVE, 1.0, 0.0
        self.events.append("registered")

    def _find(self, bodies, dt):
        lp = self._last_pos
        reach = 0.25 + 4.0 * (dt + self._gone)        # how far a person can have moved

        def near(b):
            h = b.hip
            return ((h[0] - lp[0]) ** 2 + (h[2] - lp[2]) ** 2) ** 0.5 <= reach

        if self._gone <= BRIDGE:
            # 1. same tracker ID, and it has not jumped across the room
            for b in bodies:
                if b.track_id == self.track_id and near(b):
                    return b
        # 2. a body that matches the stored signature; a new ID alone is never trusted
        best, best_d = None, 1.0
        for b in bodies:
            d = signature_distance(measures(b), self.measures, POSE_FREE, slack=1.5)
            cd = color_distance(b.color, self.color)
            if cd is not None:
                d = d * 0.7 + cd * 3.0
            if self._gone <= BRIDGE and not near(b):
                continue
            if d < best_d:
                best, best_d = b, d
        return best
