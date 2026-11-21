"""The round's best moment, played back as a slow figure before the result.

Seeing your own body on the screen is the heart of a camera game, and the most
fun part of a round is over in a blink. Moments keeps every body frame of a
round (numbers only, no picture), and when the round ends picks the one moment
worth showing again: the highest jump, the fastest hand, the highest knee, the
deepest squat, or one the game itself pointed at with ctx.moment(). The shell
plays it back at half speed with a trail, with what it measured: "LĒCIENS 31 CM".

Nothing here touches the rules: a round is the same with or without it.
"""
import math

from .frames import Body

SPAN = 0.8              # seconds kept before and after the instant
SLOW = 0.5              # playback speed
WORTH = 0.55            # below this nothing is shown
# what counts as a full-score moment of each kind
FULL_JUMP = 0.30        # hip rise, leg lengths
FULL_KICK = 0.38        # a knee this far above where it stands, leg lengths
FULL_HAND = 6.0         # wrist speed, arm lengths a second
FULL_SQUAT = 0.42       # hip drop, leg lengths


def _mid3(a, b, c):
    return tuple(sorted(v)[1] for v in zip(a, b, c))


def _med(a, b, c):
    """The middle one of three numbers (sorting them is slow, and this runs every frame)."""
    if a > b:
        a, b = b, a
    return a if c < a else b if c > b else c


def _mid2(a, b, c):
    """_mid3 for x and y only: all the weighing looks at."""
    return (_med(a[0], b[0], c[0]), _med(a[1], b[1], c[1]))


class Clip:
    def __init__(self, kind, frames, base, label=None, stat=None, slot=0, score=0.0, at=0.0):
        self.kind, self.frames, self.base = kind, frames, base      # frames: [(t, joints)]
        self.label, self.stat, self.slot, self.score, self.at = label, stat, slot, score, at
        self.t0 = frames[0][0]
        self.length = (frames[-1][0] - self.t0) / SLOW               # seconds on the screen
        xs = [(j["l_hip"][0] + j["r_hip"][0]) / 2 for _, j in frames]
        self.mid_x = (min(xs) + max(xs)) / 2

    def body(self, shown):
        """The body `shown` seconds into the playback, eased between camera frames."""
        t = self.t0 + max(0.0, shown) * SLOW
        fr = self.frames
        if t >= fr[-1][0]:
            return Body(0, fr[-1][1])
        for (t0, a), (t1, b) in zip(fr, fr[1:]):
            if t0 <= t <= t1:
                f = 0.0 if t1 <= t0 else (t - t0) / (t1 - t0)
                return Body(0, {n: tuple(p + (b[n][i] - p) * f for i, p in enumerate(a[n]))
                                for n in a if n in b})
        return Body(0, fr[0][1])

    def trail(self, shown, n=4, gap=0.22):
        """Earlier bodies for an afterimage, oldest first."""
        return [self.body(shown - gap * i) for i in range(n, 0, -1) if shown - gap * i > 0]


class Moments:
    """One player's round. feed() every camera frame, note() what the game points at.

    A round has no end by the clock now, so it can last many minutes: the moments
    are weighed as the frames come in, and only the frames around the best of each
    kind (and the last second) are kept. Memory stays flat and the end of a long
    round does not stall while a whole round of frames is gone through."""

    KEEP_NOTES = 3          # frames are kept around this many of the game's strongest notes
    PRUNE_EVERY = 300       # frames between tidy-ups

    def __init__(self, base, slot=0, scale=1.0):
        self.base, self.slot = base, slot
        self.scale = scale              # real metres per measured metre (a webcam's guess put right)
        self.frames = []                # (round time, joints): the frames still worth keeping
        self.notes = []                 # (round time, label, strength)
        self._best = {}                 # kind -> (score, round time, stat)
        self._fed = 0                   # frames since the last tidy-up

    def feed(self, t, pf):
        if not self.frames or t > self.frames[-1][0]:
            self.frames.append((t, dict(pf.body.joints)))
            if len(self.frames) >= 3:
                self._weigh(*self.frames[-3:])
            self._fed += 1
            if self._fed >= self.PRUNE_EVERY:
                self._prune()

    def note(self, t, label=None, strength=1.0):
        self.notes.append((t, label, max(0.0, min(1.0, strength))))

    def _weigh(self, fa, fj, fb):
        """The middle of three frames, measured: a new best of its kind is remembered."""
        (ta, a), (t, j), (tb, b) = fa, fj, fb
        base, best = self.base, self._best
        need = ("l_hip", "r_hip", "l_knee", "r_knee", "l_wrist", "r_wrist", "l_shoulder", "r_shoulder")
        if tb - ta > 0.4 or not all(n in a and n in j and n in b for n in need):
            return
        knee_y = base.knee_y if base.knee_y is not None else (base.hip_y + base.ankle_y) / 2

        def hand(joints, s):            # the wrist against the chest: the hand's own speed
            w, l, r = joints[s + "_wrist"], joints["l_shoulder"], joints["r_shoulder"]
            return (w[0] - (l[0] + r[0]) / 2, w[1] - (l[1] + r[1]) / 2)

        # the middle of three frames: one misplaced joint is not a record
        p = {n: _mid2(a[n], j[n], b[n]) for n in need}
        hip_y = (p["l_hip"][1] + p["r_hip"][1]) / 2
        knees = min(p["l_knee"][1], p["r_knee"][1]) - knee_y       # feet are never looked at
        rise = (hip_y - base.hip_y) / base.leg
        if knees > 0.04 * base.leg and rise > 0.10:
            cm = min(rise * base.leg, knees + 0.05 * base.leg) * self.scale * 100
            best["jump"] = max(best.get("jump", (0, 0, 0)), (rise / FULL_JUMP, t, cm))
        for s in ("l", "r"):
            lift = (p[s + "_knee"][1] - knee_y) / base.leg
            other = (p[("r" if s == "l" else "l") + "_knee"][1] - knee_y) / base.leg
            if lift > 0.15 and other < 0.04:
                best["kick"] = max(best.get("kick", (0, 0, 0)),
                                   (lift / FULL_KICK, t, lift * base.leg * self.scale * 100))
            dt = tb - ta
            w0, w1, w2 = hand(a, s), hand(j, s), hand(b, s)
            v = math.hypot(w2[0] - w0[0], w2[1] - w0[1]) / dt
            # both halves must move, the same way: a wrist misplaced for one frame does neither
            d1 = math.hypot(w1[0] - w0[0], w1[1] - w0[1])
            d2 = math.hypot(w2[0] - w1[0], w2[1] - w1[1])
            same_way = ((w1[0] - w0[0]) * (w2[0] - w1[0]) + (w1[1] - w0[1]) * (w2[1] - w1[1]) > 0
                        and min(d1, d2) > 0.25 * (d1 + d2))
            if v / base.arm > 4.0 and same_way:
                kmh = v * self.scale * 3.6
                best["hand"] = max(best.get("hand", (0, 0, 0)), (v / base.arm / FULL_HAND, t, kmh))
        drop = -rise
        if drop > 0.25:
            best["squat"] = max(best.get("squat", (0, 0, 0)), (0.8 * drop / FULL_SQUAT, t, None))

    def _top_notes(self):
        # the order best() tries them in: strongest first, of equals the earliest
        return sorted(self.notes, key=lambda n: -n[2])[:self.KEEP_NOTES]

    def _prune(self):
        """Forget frames no clip can use: far from every best moment and older than
        a clip's span (a new best needs that much before it)."""
        self._fed = 0
        if not self.frames:
            return
        keep_t = [t for _, t, _ in self._best.values()] + [t for t, _, _ in self._top_notes()]
        recent = self.frames[-1][0] - SPAN - 0.2
        self.frames = [f for f in self.frames
                       if f[0] >= recent or any(abs(f[0] - t) <= SPAN for t in keep_t)]

    def _candidates(self):
        out = [(min(score, 1.3), t, kind, None, stat) for kind, (score, t, stat) in self._best.items()]
        for t, label, strength in self.notes:
            out.append((0.9 + 0.6 * strength, t, "game", label, None))
        return out

    def best(self):
        """The Clip worth showing, or None."""
        if len(self.frames) < 10:
            return None
        cands = sorted(self._candidates(), reverse=True, key=lambda c: c[0])
        for score, t, kind, label, stat in cands:
            if score < WORTH:
                break
            clip = [(ft, j) for ft, j in self.frames if t - SPAN <= ft <= t + SPAN]
            if len(clip) >= 8 and clip[-1][0] - clip[0][0] >= SPAN:
                return Clip(kind, clip, self.base, label, stat, self.slot, score, t)
        return None


def pick(moments):
    """The best clip among several players' rounds."""
    clips = [c for c in (m.best() for m in moments if m is not None) if c is not None]
    return max(clips, key=lambda c: c.score) if clips else None
