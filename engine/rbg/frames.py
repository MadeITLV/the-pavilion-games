"""Bodies, player frames and body measures.

World coordinates are metres: x grows toward the player's right hand (the
picture is mirrored), y grows upward, z is the distance from the camera.
"""
from dataclasses import dataclass, field
import math

JOINTS = ["nose", "l_eye", "r_eye", "l_ear", "r_ear", "l_shoulder", "r_shoulder",
          "l_elbow", "r_elbow", "l_wrist", "r_wrist", "l_hip", "r_hip",
          "l_knee", "r_knee", "l_ankle", "r_ankle"]
SIDES = {"left": "l", "right": "r"}
LO_W, LO_H = 320, 180

# hand pointer mapping: wrist against the shoulders, in arm lengths, to screen units
PTR_X_GAIN = 145.0
PTR_Y_GAIN = 100.0


def dist(a, b):
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2)


def mid(a, b):
    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2)


def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


@dataclass
class Body:
    track_id: int
    joints: dict
    conf: dict = field(default_factory=dict)
    color: tuple | None = None          # mean torso colour, RGB
    raw: list | None = None             # the pose model's own points [u, v, conf], for tuning

    def has(self, *names):
        return all(n in self.joints for n in names)

    @property
    def complete(self):
        return self.has("nose", "l_shoulder", "r_shoulder", "l_hip", "r_hip",
                        "l_wrist", "r_wrist", "l_ankle", "r_ankle",
                        "l_knee", "r_knee", "l_elbow", "r_elbow")

    @property
    def hip(self):
        return mid(self.joints["l_hip"], self.joints["r_hip"])

    @property
    def chest(self):
        return mid(self.joints["l_shoulder"], self.joints["r_shoulder"])

    def to_json(self):
        return {"id": self.track_id,
                "j": {k: [round(c, 4) for c in v] for k, v in self.joints.items()},
                "c": list(self.color) if self.color else None,
                **({"r": self.raw} if self.raw else {})}

    @staticmethod
    def from_json(d):
        return Body(d["id"], {k: tuple(v) for k, v in d["j"].items()},
                    color=tuple(d["c"]) if d.get("c") else None, raw=d.get("r"))


@dataclass
class BodiesFrame:
    t: float
    bodies: list

    def to_json(self):
        return {"t": round(self.t, 4), "b": [b.to_json() for b in self.bodies]}

    @staticmethod
    def from_json(d):
        return BodiesFrame(d["t"], [Body.from_json(b) for b in d["b"]])


MEASURE_KEYS = ("height", "shoulder_w", "torso", "leg", "arm")


def measures(body):
    """Body proportions in metres. Needs a complete body."""
    j = body.joints
    ankle = mid(j["l_ankle"], j["r_ankle"])
    leg = (dist(j["l_hip"], j["l_knee"]) + dist(j["l_knee"], j["l_ankle"]) +
           dist(j["r_hip"], j["r_knee"]) + dist(j["r_knee"], j["r_ankle"])) / 2
    arm = (dist(j["l_shoulder"], j["l_elbow"]) + dist(j["l_elbow"], j["l_wrist"]) +
           dist(j["r_shoulder"], j["r_elbow"]) + dist(j["r_elbow"], j["r_wrist"])) / 2
    return {
        "height": (j["nose"][1] - ankle[1]) * 1.09,
        "shoulder_w": dist(j["l_shoulder"], j["r_shoulder"]),
        "torso": dist(body.chest, body.hip),
        "leg": leg,
        "arm": arm,
    }


@dataclass
class Baseline:
    """The player standing still, captured at registration."""
    hip_y: float
    ankle_y: float
    height: float
    leg: float
    torso: float
    shoulder_w: float
    arm: float
    spot_x: float
    spot_z: float
    knee_y: float = None        # None in tapes made before knees were kept: see PlayerFrame.knee_lift


@dataclass
class PlayerFrame:
    """One registered player's body at one camera frame."""
    t: float
    slot: int
    body: Body
    base: Baseline

    @property
    def joints(self):
        return self.body.joints

    def j(self, name):
        return self.body.joints[name]

    @property
    def hip(self):
        return self.body.hip

    @property
    def chest(self):
        return self.body.chest

    # ---- ready-made signals -------------------------------------------
    @property
    def hip_drop(self):
        """How far the hips are below standing, in leg lengths."""
        return (self.base.hip_y - self.hip[1]) / self.base.leg

    @property
    def offset_x(self):
        """Sideways offset from the standing spot, in body heights."""
        return (self.hip[0] - self.base.spot_x) / self.base.height

    def knee_lift(self, side):
        """How far a knee is above where it was when the player joined, in leg
        lengths. The knees are the lowest part of the body the engine counts on:
        feet are often out of the picture."""
        ky = self.base.knee_y
        if ky is None:
            ky = (self.base.hip_y + self.base.ankle_y) / 2
        return (self.j(SIDES[side] + "_knee")[1] - ky) / self.base.leg

    @property
    def flat(self):
        """True when the body has no depth of its own (a webcam): every joint sits
        at the same distance, so nothing can be read from z."""
        z = self.hip[2]
        return all(abs(p[2] - z) < 1e-3 for p in self.body.joints.values())

    @property
    def distance(self):
        """Distance from the camera, metres. A webcam guesses it from how long the
        torso looks, so a player who bends forward seems to step back, and the
        whole body is scaled up with the mistake. The shoulders give that away:
        they cannot be wider than when the player joined."""
        z = self.hip[2]
        if self.flat and self.base.shoulder_w > 0:
            j = self.body.joints
            wide = math.hypot(j["l_shoulder"][0] - j["r_shoulder"][0],
                              j["l_shoulder"][1] - j["r_shoulder"][1]) / self.base.shoulder_w
            if wide > 1.0:
                z /= min(wide, 2.0)
        return z

    @property
    def offset_z(self):
        """Toward or away from the camera against the standing spot, in body heights."""
        return (self.distance - self.base.spot_z) / self.base.height

    @property
    def lean_deg(self):
        """Torso lean, degrees, positive toward the player's right."""
        c, h = self.chest, self.hip
        return math.degrees(math.atan2(c[0] - h[0], max(1e-6, c[1] - h[1])))

    def hand(self, side):
        """Wrist against the shoulders in arm lengths: (out, up, toward camera)."""
        s = SIDES[side]
        w, c = self.j(s + "_wrist"), self.chest
        sh = self.j(s + "_shoulder")
        a = self.base.arm
        return ((w[0] - c[0]) / a, (w[1] - c[1]) / a, (sh[2] - w[2]) / a)

    def pointer_xy(self, side):
        """Hand as a screen position in 320x180 units."""
        out, up, _ = self.hand(side)
        return (LO_W / 2 + out * PTR_X_GAIN, LO_H / 2 - up * PTR_Y_GAIN)


def hand_from_pointer(x, y):
    """Inverse of pointer_xy: (out, up) in arm lengths."""
    return ((x - LO_W / 2) / PTR_X_GAIN, (LO_H / 2 - y) / PTR_Y_GAIN)
