"""What a game reads each tick: actions, events and hand pointers."""
from dataclasses import dataclass
import math
import re
from .crowd import Crowd
from .frames import clamp, SIDES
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


class Pointer:
    def __init__(self, side):
        self.side = side
        self.x, self.y = 160.0, 120.0
        self.tx, self.ty = self.x, self.y
        self.vx = self.vy = 0.0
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
        else:
            self.x, self.y = tx, ty
        self._prev = h
        self.tx, self.ty = tx, ty
        self._age = 0.0

    def tick(self, dt):
        self._age += dt
        k = 1.0 - math.exp(-dt * 30.0)
        self.x += (self.tx - self.x) * k
        self.y += (self.ty - self.y) * k
        if self._age > 0.25:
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
        self._last_t = None
        self._active = "right"

    def reset(self):
        for a in self.actions.values():
            a.reset()
        self.events, self.t, self._last_t = [], 0.0, None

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
        self.events = []
        for a in self.actions.values():
            a.tick(dt, self.t)
            self.events.extend(a.fired)
        for p in self.pointers.values():
            p.tick(dt)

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

    def pointer(self, side=None):
        if side is None:
            l, r = self.pointers["left"], self.pointers["right"]
            other = l if self._active == "right" else r
            cur = self.pointers[self._active]
            if other.tracked and (not cur.tracked or other.y < cur.y - 25):
                self._active = other.side
            return self.pointers[self._active]
        return self.pointers[side]
