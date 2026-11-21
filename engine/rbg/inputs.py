"""What a game reads each tick: actions, events and hand pointers."""
from dataclasses import dataclass
import math
import re
from .crowd import Crowd
from .frames import clamp, SIDES, Body, LO_W, LO_H
from .moves import LIBRARY, Move

NAME_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")


@dataclass
class Event:
    action: str
    kind: str = "fire"
    strength: float = 1.0
    side: str | None = None
    x: float | None = None
    y: float | None = None
    x0: float | None = None
    y0: float | None = None
    t: float = 0.0


class Action:
    """One named action: a move plus the on/hold bookkeeping every action shares."""

    def __init__(self, name, move, on=None, hold=None):
        self.name, self.move = name, move
        self.on_at = move.default_on if on is None else float(on)
        self.hold = None if hold is None else float(hold)
        self.reset()

    def reset(self):
        self.move.reset()
        self.level = self.value = 0.0
        self.is_on = False
        self.held = 0.0
        self.hold_fired = False
        self.down = self.up = False
        self.fired = []

    def begin_tick(self):
        self.down = self.up = False
        self.fired = []

    def feed(self, frame, dt, t):
        self.level, self.value, evs = self.move.update(frame, dt)
        for e in evs:
            self.fired.append(Event(self.name, t=t, **e))
        if not self.is_on and self.level >= self.on_at:
            self.is_on, self.down = True, True
            self.held, self.hold_fired = 0.0, False
        elif self.is_on and self.level < self.on_at * 0.8:
            self.is_on, self.up = False, True
            self.held = 0.0

    def tick(self, dt, t):
        if self.is_on:
            self.held += dt
            if self.hold is not None and not self.hold_fired and self.held >= self.hold:
                self.hold_fired = True
                self.fired.append(Event(self.name, t=t))


POINTER_LEAD = 0.07         # seconds a moving hand pointer is drawn ahead of the camera


class Pointer:
    def __init__(self, side):
        self.side = side
        self.x, self.y = 160.0, 120.0
        self.tx, self.ty = self.x, self.y
        self.vx = self.vy = 0.0
        self.svx = self.svy = 0.0       # the same speed, steadied: what the lead is taken from
        self.speed = 0.0
        self.tracked = False
        self._prev = None
        self._age = 9.0

    def feed(self, frame, dt):
        s = SIDES[self.side]
        self.tracked = frame.body.conf.get(s + "_wrist", 1.0) > 0.3
        h = frame.hand(self.side)
        tx, ty = frame.pointer_xy(self.side)
        if self._prev is not None and dt > 0:
            self.speed = math.hypot(h[0] - self._prev[0], h[1] - self._prev[1]) / dt
            self.vx, self.vy = (tx - self.tx) / dt, (ty - self.ty) / dt
            k = clamp(dt * 12.0)
            self.svx += (self.vx - self.svx) * k
            self.svy += (self.vy - self.svy) * k
        else:
            self.x, self.y = tx, ty
        self._prev = h
        self.tx, self.ty = tx, ty
        self._age = 0.0

    def tick(self, dt):
        self._age += dt
        k = 1.0 - math.exp(-dt * 30.0)
        ax, ay = self.tx, self.ty
        if POINTER_LEAD > 0:
            # A moving hand is drawn a little ahead of where the camera last saw it, to
            # take back part of the camera's delay. A resting hand is left alone.
            sp = math.hypot(self.svx, self.svy)
            lead = POINTER_LEAD * clamp((sp - 40.0) / 80.0)
            if lead > 0:
                far = min(1.0, 24.0 / (sp * lead))
                ax += self.svx * lead * far
                ay += self.svy * lead * far
        self.x += (ax - self.x) * k
        self.y += (ay - self.y) * k
        if self._age > 0.25:
            self.svx = self.svy = 0.0
            self.speed = self.vx = self.vy = 0.0
            self.tracked = False


def build_actions(controls, local_moves=None):
    """controls: the parsed controls.toml. Returns {name: Action}."""
    out = {}
    for name, spec in (controls.get("actions") or {}).items():
        if not NAME_RE.match(name):
            raise ValueError(f"action name {name!r}: use upper case ASCII letters, digits, underscore")
        spec = dict(spec)
        mv = spec.pop("move", None)
        on, hold = spec.pop("on", None), spec.pop("hold", None)
        if mv is None:
            raise ValueError(f"action {name}: missing 'move'")
        if mv.startswith("local:"):
            cls = (local_moves or {}).get(mv[6:])
            if cls is None:
                raise ValueError(f"action {name}: no class {mv[6:]} in the game's moves.py")
        else:
            cls = LIBRARY.get(mv)
            if cls is None:
                raise ValueError(f"action {name}: unknown move {mv!r}; known: {sorted(LIBRARY)}")
        try:
            move = cls(**spec)
        except ValueError as e:
            raise ValueError(f"action {name}: {e}") from None
        out[name] = Action(name, move, on, hold)
    return out


class PlayerInput:
    """One player's input for one tick. This is the `inp` a game receives."""

    def __init__(self, actions=None, slot=0):
        self.slot = slot
        self.actions = actions or {}
        self.pointers = {"left": Pointer("left"), "right": Pointer("right")}
        self.events = []
        self.frame = None
        self.t = 0.0
        self.players = [self]
        self.crowd = Crowd()            # the app swaps in the live one
        self.present = False            # True while this player's body is in view
        self.body = None                # the body, eased to the screen's 60 a second, or None
        self._recent, self._listen = {}, None
        self.exertion, self._ex_prev = 0.0, {}     # 0..1: how hard the last quarter minute was
        self._stage = (LO_W / 2, LO_H - 10.0, 100.0, True)
        self._last_t = None
        self._active = "right"

    def reset(self):
        for a in self.actions.values():
            a.reset()
        self.events, self.t, self._last_t = [], 0.0, None
        self._recent, self._listen = {}, None
        self.exertion, self._ex_prev = 0.0, {}

    # ---- engine side ---------------------------------------------------
    def tick(self, dt, frames):
        self.t += dt
        for a in self.actions.values():
            a.begin_tick()
        if frames:
            self.present, self._unseen = True, 0.0
        else:
            self._unseen = getattr(self, "_unseen", 0.0) + dt
            if self._unseen > 0.5:
                self.present = False
        for f in frames:
            cdt = 0.0 if self._last_t is None else max(0.0, f.t - self._last_t)
            if cdt > 0.5:               # a gap (pause, lost player): do not invent speed
                cdt = 0.0
            self._last_t = f.t
            self.frame = f
            for a in self.actions.values():
                a.feed(f, cdt, self.t)
            for p in self.pointers.values():
                p.feed(f, cdt)
            if cdt > 0:
                from .moves import _motion, _LIMBS
                mean, _ = _motion(f, self._ex_prev, cdt, _LIMBS)
                self.exertion += (clamp(mean / 0.5) - self.exertion) * clamp(cdt / 15.0)
            else:
                self._ex_prev.clear()
        self.events = []
        for name, a in self.actions.items():
            a.tick(dt, self.t)
            if self._listen is not None and name not in self._listen:
                a.fired, a.down, a.up = [], False, False       # not asked for now: stays quiet
                continue
            self.events.extend(a.fired)
            if a.fired:
                self._recent[name] = a.fired[-1]
        for p in self.pointers.values():
            p.tick(dt)
        self._ease_body(dt)

    def _ease_body(self, dt):
        """The camera gives 25 to 30 bodies a second, the screen 60 frames: glide
        each joint toward its newest place so a drawn figure does not step."""
        f = self.frame
        if f is None or not self.present:
            self.body = None
            return
        target = f.body.joints
        if self.body is None:
            self.body = Body(f.body.track_id, dict(target))
            return
        k = 1.0 - math.exp(-dt * 22.0)
        old = self.body.joints
        self.body.joints = {n: (tuple(a + (b - a) * k for a, b in zip(old[n], t)) if n in old else t)
                            for n, t in target.items()}

    # ---- the player's own figure on the screen ---------------------------
    def stage(self, cx=LO_W / 2, floor_y=LO_H - 10.0, height=100.0, follow=True):
        """Where this player's figure stands in the picture: feet at (cx, floor_y),
        `height` screen units tall when standing. follow=True moves it sideways with
        the player's own steps. mirror(), touch() and g.figure(inp) all use this."""
        self._stage = (float(cx), float(floor_y), float(height), bool(follow))

    def mirror(self):
        """The player's joints as screen points, {name: (x, y)}, like a mirror: the
        right hand is on the right. Empty while the player is not seen."""
        f, b = self.frame, self.body
        if b is None or f is None:
            return {}
        cx, floor_y, height, follow = self._stage
        base = f.base
        s = height / max(0.5, base.height)
        ref_x = base.spot_x if follow else b.hip[0]
        return {n: (cx + (x - ref_x) * s, floor_y - (y - base.ankle_y) * s)
                for n, (x, y, _) in b.joints.items()}

    def touch(self, x, y, r=6.0, parts=None):
        """The name of the body part within r of the screen point (x, y), or None.
        parts: only these joints, e.g. ("l_wrist", "r_wrist") or ("nose",)."""
        best, best_d = None, r
        for n, (px, py) in self.mirror().items():
            if parts is not None and n not in parts:
                continue
            d = math.hypot(px - x, py - y)
            if d <= best_d:
                best, best_d = n, d
        return best

    # ---- game side -----------------------------------------------------
    def _a(self, name):
        try:
            return self.actions[name]
        except KeyError:
            raise KeyError(f"action {name!r} is not in controls.toml "
                           f"(bound: {sorted(self.actions)})") from None

    def level(self, name):
        return self._a(name).level

    def value(self, name):
        return self._a(name).value

    def held(self, name):
        return self._a(name).held

    def down(self, name):
        return self._a(name).down

    def up(self, name):
        return self._a(name).up

    def fired(self, name):
        f = self._a(name).fired
        return f[0] if f else None

    def recent(self, name, seconds=0.2, take=True):
        """The Event if the move fired within the last `seconds`, else None. Use it
        where timing matters, so a jump a moment before the obstacle still counts:
        the body is slower than a button and the camera adds its own delay.
        take=True hands each fire out once."""
        e = self._recent.get(name)
        if name not in self.actions:
            self._a(name)
        if e is None or self.t - e.t > seconds:
            return None
        if take:
            del self._recent[name]
        return e

    def listen(self, *names):
        """Only these actions fire, turn on and off from now on; the rest stay quiet
        (their levels are still read). Call with no names to hear everything again.
        Asking only for the move that matters now is the surest cure for one
        move setting off another."""
        for n in names:
            self._a(n)
        self._listen = set(names) if names else None

    def pointer(self, side=None):
        if side is None:
            l, r = self.pointers["left"], self.pointers["right"]
            other = l if self._active == "right" else r
            cur = self.pointers[self._active]
            if other.tracked and (not cur.tracked or other.y < cur.y - 25):
                self._active = other.side
            return self.pointers[self._active]
        return self.pointers[side]
