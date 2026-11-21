"""Tapes and the demo reel: the best round of each game, played again.

While a round is played the engine keeps a tape: the seed and, tick by tick,
what the player's body did. A game is a pure function of those, so playing the
tape back gives the same round. The best tape of each game is kept in
data/demos/ and shown on the attract screen: real play by a real visitor, which
teaches the game better than any instruction.

A tape holds skeleton numbers only, no pictures. Forgetting a profile deletes
that person's tapes.
"""
import gzip
import json
import os
import random

from .contract import Context, Player, Result
from .crowd import Crowd
from .flow import Flow
from .frames import Baseline, Body, PlayerFrame
from .inputs import PlayerInput

VERSION = 1
MIN_SECONDS = 8.0          # shorter rounds are not worth showing
MAX_TICKS = 60 * 60 * 6    # six minutes at 60 a second; a longer round is not taped


def _r(v):
    return round(v, 3)


def tape_path(data_dir, game_id):
    return os.path.join(data_dir, "demos", game_id + ".json.gz")


class Tape:
    """Records one round. The app calls tick() once per played frame."""

    def __init__(self, spec, seed, mode, players, bases, flow, record):
        self.head = {
            "v": VERSION, "game": spec.id, "rules": spec.rules, "seed": seed, "mode": mode,
            "flow": flow.start, "record": record,
            "players": [{"name": p.name, "guest": p.guest, "pid": p.profile_id, "best": p.best,
                         "height": p.height, "flow": p.flow.start if p.flow else None,
                         "base": [getattr(b, k) for k in Baseline.__dataclass_fields__] if b else None}
                        for p, b in zip(players, bases)],
        }
        self.ticks = []
        self.full = False

    def tick(self, dt, frame_lists, crowd=None):
        """dt and, per player, the camera frames that reached the game this tick."""
        if len(self.ticks) >= MAX_TICKS:
            self.full = True
            return
        # every number exactly as the game saw it: a millimetre of rounding is enough
        # for a round to come out differently
        row = [dt, [[[f.t, {n: list(xyz) for n, xyz in f.body.joints.items()}]
                     for f in frames] for frames in frame_lists]]
        if crowd is not None and crowd.count:
            row.append([crowd.count, crowd.cheer, crowd.energy, crowd.jumps, int(crowd.cheered)])
        self.ticks.append(row)

    def seconds(self):
        return sum(t[0] for t in self.ticks)

    def save(self, data_dir, result):
        """Keep this tape if it is the best seen for its game. Returns the path or None."""
        if self.full or self.head["mode"] != "1p" or self.seconds() < MIN_SECONDS:
            return None
        path = tape_path(data_dir, self.head["game"])
        old = load_head(path)
        if old and old.get("rules") == self.head["rules"] and old.get("score", -1) > int(result.score):
            return None
        os.makedirs(os.path.dirname(path), exist_ok=True)
        head = dict(self.head, score=int(result.score), title=result.title, seconds=_r(self.seconds()))
        tmp = path + ".tmp"
        with gzip.open(tmp, "wt", encoding="utf-8") as f:
            f.write(json.dumps(head, ensure_ascii=False, separators=(",", ":")) + "\n")
            for t in self.ticks:
                f.write(json.dumps(t, separators=(",", ":")) + "\n")
        os.replace(tmp, path)
        return path


def load_head(path):
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return json.loads(f.readline())
    except (OSError, ValueError, EOFError):
        return None


def load(path):
    """(head, ticks) or None for a file that cannot be read."""
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            head = json.loads(f.readline())
            ticks = [json.loads(line) for line in f if line.strip()]
        return (head, ticks) if head.get("v") == VERSION else None
    except (OSError, ValueError, EOFError):
        return None


def forget(data_dir, profile_id):
    """Delete the tapes that show this profile's body."""
    folder = os.path.join(data_dir, "demos")
    if profile_id is None or not os.path.isdir(folder):
        return
    for name in os.listdir(folder):
        path = os.path.join(folder, name)
        head = load_head(path) if name.endswith(".json.gz") else None
        if head and any(p.get("pid") == profile_id for p in head.get("players", [])):
            os.remove(path)


class _TapeCrowd(Crowd):
    def set(self, row):
        self.count, self.cheer, self.energy, self.jumps = (row[0], row[1], row[2], row[3]) if row else (0, 0.0, 0.0, 0)
        self.cheered = bool(row[4]) if row else False


class _Quiet:
    """A demo makes no sound."""

    def __getattr__(self, name):
        return lambda *a, **k: None


class Playback:
    """Plays one tape through its game. step() until .done."""

    def __init__(self, spec, head, ticks):
        self.spec, self.head, self.ticks = spec, head, ticks
        if head.get("game") != spec.id or head.get("rules") != spec.rules:
            raise ValueError("tape is for another game or older rules")
        self.players, self.bases = [], []
        for i, p in enumerate(head["players"]):
            pl = Player(p["name"], i, p.get("best"), p.get("guest", True), None, p.get("height"))
            pl.flow = Flow(p["flow"]) if p.get("flow") is not None else None
            self.players.append(pl)
            self.bases.append(Baseline(*p["base"]) if p.get("base") else None)
        one = head["mode"] == "1p"
        flow = self.players[0].flow if one and self.players[0].flow else Flow(head.get("flow", 0.3))
        seed = head["seed"]
        self.ctx = Context(spec, self.players, head.get("record"), seed, random.Random(seed), _Quiet(),
                           mode=head["mode"], flow=flow)
        self.inps = [PlayerInput(spec.actions(), slot=i) for i in range(len(self.players))]
        self.crowd = _TapeCrowd()
        for inp in self.inps:
            inp.players = self.inps
            inp.crowd = self.crowd
        self.game = spec.load()()
        self.game.start(self.ctx)
        self.i = 0
        self.t = 0.0
        self.result = None
        self.done = False
        self.bodies = [None] * len(self.players)      # each player's latest body, for drawing
        self._held = [[] for _ in self.players]

    def step(self):
        """One recorded tick. Returns its dt (0.0 when the tape is over)."""
        if self.done or self.i >= len(self.ticks):
            self.done = True
            return 0.0
        row = self.ticks[self.i]
        self.i += 1
        dt = row[0]
        self.t += dt
        fx = self.ctx.fx
        fx.update(dt)
        for k, frames in enumerate(row[1]):
            for t, joints in frames:
                body = Body(k + 1, {n: tuple(v) for n, v in joints.items()})
                self.bodies[k] = body
                self._held[k].append(PlayerFrame(t, k, body, self.bases[k]))
        if not fx.frozen:
            self.crowd.set(row[2] if len(row) > 2 else None)
            for inp, held in zip(self.inps, self._held):
                inp.tick(dt, held)
                held.clear()
            res = self.game.update(dt, self.inps[0])
            if isinstance(res, Result):
                self.result, self.done = res, True
        return dt

    def draw(self, g):
        self.game.draw(g)
        self.ctx.fx.draw(g)


class DemoReel:
    """The tapes of the games in the menu, one after another, for the attract screen.

        reel = DemoReel(specs, data_dir)
        if reel.available():
            reel.update(dt)
            surface = reel.frame()          # the game picture, 320*scale by 180*scale
            reel.spec, reel.name, reel.score_text, reel.progress, reel.body()

    Drawing happens on the reel's own layers, so it never disturbs the screen that
    shows it. Scale the surface into any rect.
    """

    def __init__(self, specs, data_dir, scale=2, pause=1.5):
        self.specs, self.data_dir, self.scale, self.pause = list(specs), data_dir, scale, pause
        self.play = None
        self.spec = None
        self._g = None
        self._next = 0
        self._rest = 0.0
        self._owed = 0.0
        self._surface = None
        self._bad = {}              # game id -> mtime of a tape that failed, not tried again

    def paths(self):
        out = []
        for s in self.specs:
            p = tape_path(self.data_dir, s.id)
            if os.path.exists(p) and self._bad.get(s.id) != os.path.getmtime(p):
                out.append((s, p))
        return out

    def available(self):
        return self.play is not None or bool(self.paths())

    # what is showing
    @property
    def name(self):
        """The name of the player on the tape, or None for a guest."""
        if self.play is None:
            return None
        p = self.play.head["players"][0]
        return None if p.get("guest", True) else p["name"]

    @property
    def score_text(self):
        return self.spec.format_score(self.play.head.get("score", 0)) if self.play else ""

    @property
    def progress(self):
        return self.play.i / max(1, len(self.play.ticks)) if self.play else 0.0

    def body(self, slot=0):
        """The taped player's body right now (metres), to draw a figure beside the game."""
        return self.play.bodies[slot] if self.play and slot < len(self.play.bodies) else None

    def base(self, slot=0):
        return self.play.bases[slot] if self.play and slot < len(self.play.bases) else None

    def _start(self):
        paths = self.paths()
        if not paths:
            return
        spec, path = paths[self._next % len(paths)]
        self._next += 1
        loaded = load(path)
        try:
            if loaded is None:
                raise ValueError("unreadable tape")
            self.play, self.spec = Playback(spec, *loaded), spec
            self._owed = 0.0
        except Exception as e:                 # a tape from other rules, a game that changed
            self._bad[spec.id] = os.path.getmtime(path)
            print(f"demo: {spec.id} tape skipped ({type(e).__name__}: {e})")
            self.play = None

    def skip(self):
        """On to the next game's tape."""
        self.play, self._rest = None, 0.0

    def update(self, dt):
        if self.play is None:
            self._rest -= dt
            if self._rest <= 0:
                self._start()
            if self.play is None:
                return
        self._owed += dt
        try:
            while self._owed > 0 and not self.play.done:
                self._owed -= self.play.step() or self._owed
            self._render()
        except Exception as e:
            self._bad[self.spec.id] = os.path.getmtime(tape_path(self.data_dir, self.spec.id))
            print(f"demo: {self.spec.id} tape stopped ({type(e).__name__}: {e})")
            self.play = None
            return
        if self.play.done:
            self.play, self._rest = None, self.pause

    def _render(self):
        import pygame
        from .render import G, LO_W, LO_H
        if self._g is None:
            self._g = G(self.scale)
            self._g.crt = "off"
            self._surface = pygame.Surface((LO_W * self.scale, LO_H * self.scale))
        g = self._g
        g.begin()
        self.play.draw(g)
        g.present(self._surface)

    def frame(self):
        """The latest picture, or None before the first update."""
        return self._surface
