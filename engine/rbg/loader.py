"""Finds games on disk, validates them and loads their code."""
import importlib.util
import os
import re
import sys
import tomllib
from . import font
from .contract import Game
from .inputs import build_actions
from .moves import Move

ID_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


class GameError(Exception):
    pass


def _flatten(d, prefix=""):
    out = {}
    for k, v in d.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(_flatten(v, key + "."))
        else:
            out[key] = v
    return out


def _toml(path, required=True):
    if not os.path.exists(path):
        if required:
            raise GameError(f"missing {path}")
        return {}
    try:
        with open(path, "rb") as f:
            return tomllib.load(f)
    except tomllib.TOMLDecodeError as e:
        raise GameError(f"{path}: {e}") from None


class GameSpec:
    def __init__(self, folder):
        self.folder = os.path.abspath(folder)
        self.id = os.path.basename(self.folder)
        m = self.manifest = _toml(os.path.join(self.folder, "game.toml"))
        if not ID_RE.match(self.id):
            raise GameError(f"{self.id}: folder name must be lower case letters, digits and hyphens")
        if m.get("id") != self.id:
            raise GameError(f"{self.id}: game.toml id is {m.get('id')!r}, must equal the folder name")
        self.title = m.get("title") or self.id
        self.rules = int(m.get("rules", 1))
        self.players = list(m.get("players", [1]))
        self.on_lost = m.get("on_lost", "pause")
        if self.on_lost not in ("pause", "continue"):
            raise GameError(f"{self.id}: on_lost must be 'pause' or 'continue'")
        self.score_format = (m.get("score") or {}).get("format", "{n}")
        self.cover = None
        if m.get("cover"):
            c = os.path.normpath(os.path.join(self.folder, m["cover"]))
            if os.path.exists(c):
                self.cover = c
        self.controls = _toml(os.path.join(self.folder, "controls.toml"))
        self.strings = {k: str(v) for k, v in
                        _flatten(_toml(os.path.join(self.folder, "strings.toml"), required=False)).items()}
        self.practice = m.get("practice")
        self.hidden = bool(m.get("hidden", False))
        from .sound import MOODS, MOOD_FOR_GAME
        self.music = m.get("music") or MOOD_FOR_GAME.get(self.id, "bouncy")
        if self.music not in MOODS and self.music != "off":
            raise GameError(f"{self.id}: music must be one of {', '.join(MOODS)} or off")
        amb = m.get("ambience")                  # None: the engine's list for this game (sound.AMBIENCE)
        if amb is not None and not (isinstance(amb, list) and all(isinstance(a, str) for a in amb)):
            raise GameError(f"{self.id}: ambience must be a list of sound names")
        self.ambience = amb
        self._module = None
        self._cls = None
        self._local_moves = None
        self.validate()

    # ---- checks --------------------------------------------------------
    def validate(self):
        bad = font.unsupported(self.title)
        if bad:
            raise GameError(f"{self.id}: title uses characters the font lacks: {' '.join(bad)}")
        for k, v in self.strings.items():
            bad = font.unsupported(re.sub(r"\{[^}]*\}", "", v))
            if bad:
                raise GameError(f"{self.id}: strings.toml {k!r} uses characters the font lacks: "
                                f"{' '.join(bad)}")
        try:
            self.format_score(1234)
        except Exception as e:
            raise GameError(f"{self.id}: score format {self.score_format!r}: {e}") from None
        names = list((self.controls.get("actions") or {}))
        if self.practice is None:
            self.practice = names
        for a in self.practice:
            if a not in names:
                raise GameError(f"{self.id}: practice lists {a}, which controls.toml does not bind")

    def text(self, key, **fields):
        try:
            s = self.strings[key]
        except KeyError:
            raise KeyError(f"{self.id}: strings.toml has no key {key!r}") from None
        return s.format(**fields) if fields else s

    def format_score(self, n):
        g = self._cls
        if g is not None and "format_score" in g.__dict__:
            return g.format_score(self._instance_for_format(), n)
        return self.score_format.format(n=n, whole=n // 100, cents=n % 100)

    def _instance_for_format(self):
        if getattr(self, "_fmt_obj", None) is None:
            self._fmt_obj = self._cls.__new__(self._cls)
        return self._fmt_obj

    # ---- code ----------------------------------------------------------
    def load(self):
        if self._cls is not None:
            return self._cls
        pkg = "rbg_game_" + self.id.replace("-", "_")
        init = os.path.join(self.folder, "__init__.py")
        spec = importlib.util.spec_from_file_location(
            pkg, init if os.path.exists(init) else None,
            submodule_search_locations=[self.folder])
        if spec is None or not os.path.exists(init):
            import types
            module = types.ModuleType(pkg)
            module.__path__ = [self.folder]
            module.__package__ = pkg
        else:
            module = importlib.util.module_from_spec(spec)
        sys.modules[pkg] = module
        if os.path.exists(init):
            spec.loader.exec_module(module)
        try:
            game_mod = importlib.import_module(pkg + ".game")
        except Exception as e:
            raise GameError(f"{self.id}: game.py failed to import: {type(e).__name__}: {e}") from e
        classes = [v for v in vars(game_mod).values()
                   if isinstance(v, type) and issubclass(v, Game) and v is not Game
                   and v.__module__ == game_mod.__name__]
        if len(classes) != 1:
            raise GameError(f"{self.id}: game.py must define exactly one Game subclass, "
                            f"found {len(classes)}")
        self._local_moves = {}
        if os.path.exists(os.path.join(self.folder, "moves.py")):
            mv = importlib.import_module(pkg + ".moves")
            self._local_moves = {k: v for k, v in vars(mv).items()
                                 if isinstance(v, type) and issubclass(v, Move) and v is not Move}
        self._cls = classes[0]
        self.actions()                      # validates controls against the library
        return self._cls

    def actions(self):
        try:
            return build_actions(self.controls, self._local_moves)
        except ValueError as e:
            raise GameError(f"{self.id}: controls.toml: {e}") from None


def discover(games_dir):
    """Returns ([GameSpec], [error strings])."""
    specs, errors = [], []
    if not os.path.isdir(games_dir):
        return specs, [f"no games folder at {games_dir}"]
    for name in sorted(os.listdir(games_dir)):
        folder = os.path.join(games_dir, name)
        if name.startswith((".", "_")) or not os.path.isfile(os.path.join(folder, "game.toml")):
            continue
        try:
            s = GameSpec(folder)
            s.load()
            specs.append(s)
        except GameError as e:
            errors.append(str(e))
    return specs, errors
