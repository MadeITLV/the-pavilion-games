"""Play Tirgus cirtiens on its own, before the shared engine is ready.

    pip install pygame-ce        (plain pygame 2.x works too)
    python play.py

Mouse = your right hand. Drag fast to chop, move slowly to stroke.
A / D = kick with the left / right foot.  Enter = again.  Esc = quit.

This file is a small stand-in for the engine: just enough of contract version 1
(ctx, inp, g) to run game.py unchanged. Once engine/run.py works, use
`python engine/run.py --game tirgus-cirtiens` instead and ignore this file.
Options: --seed N, --window 1280x720, --bot (plays itself), --frames DIR (save frames, no window).
"""
import argparse
import array
import importlib.util
import math
import os
import random
import sys
import tomllib
import types

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("--seed", type=int, default=None)
ap.add_argument("--window", default="1280x720")
ap.add_argument("--bot", action="store_true")
ap.add_argument("--frames", default=None)
ap.add_argument("--seconds", type=float, default=0)
ap.add_argument("--every", type=int, default=5)
args = ap.parse_args()
if args.frames:
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["SDL_AUDIODRIVER"] = "dummy"
import pygame  # noqa: E402

ARM = 144.0        # one arm length in screen units, matching the engine puppet


# ---------------------------------------------------------------- a stand-in rbg
class Game:
    pass


class Result:
    def __init__(self, score, detail=None, title=None):
        self.score, self.detail, self.title = score, detail or {}, title


ENGINE = os.path.join(HERE, "..", "..", "engine")
if os.path.isdir(os.path.join(ENGINE, "rbg")) and ENGINE not in sys.path:
    sys.path.append(ENGINE)    # inside the repo: borrow the engine's effects and sounds
try:
    import rbg  # the real engine, if it is on the path
except ImportError:
    rbg = types.ModuleType("rbg")
    rbg.Game, rbg.Result = Game, Result
    sys.modules["rbg"] = rbg

try:
    from rbg.juice import FX                 # the engine's particles, pops, shake and hit-stop
except ImportError:
    class FX:
        """No engine nearby: effects do nothing, the game still runs."""
        frozen = False

        def __init__(self, rng=None):
            pass

        def bump_scale(self, name="score", base=1.0, *a, **k):
            return base

        def combo(self, *a, **k):
            return 1

        def update(self, dt):
            pass

        def draw(self, g):
            pass

        def __getattr__(self, name):
            return lambda *a, **k: None
try:
    from rbg.sound import BUILTIN, combo_note, to_pcm
except ImportError:
    BUILTIN, combo_note, to_pcm = {}, None, None


class Pal:
    balsam, daugava, tram = (30, 26, 28), (36, 54, 79), (63, 111, 168)
    carmine, brick, amber = (158, 43, 53), (200, 85, 61), (226, 163, 58)
    verdigris, concrete, plaster = (95, 168, 143), (142, 140, 132), (239, 230, 207)
    white = (255, 255, 255)

    @staticmethod
    def lite(c, f=0.35):
        return tuple(round(a + (b - a) * f) for a, b in zip(c, (255, 250, 235)))

    @staticmethod
    def dark(c, f=0.35):
        return tuple(round(a + (b - a) * f) for a, b in zip(c, (20, 14, 22)))

    @staticmethod
    def mix(c, t, f=0.5):
        return tuple(round(a + (b - a) * f) for a, b in zip(c, t))


FONT = {
    'A': "01110 10001 10001 11111 10001 10001 10001", 'B': "11110 10001 10001 11110 10001 10001 11110",
    'C': "01111 10000 10000 10000 10000 10000 01111", 'D': "11110 10001 10001 10001 10001 10001 11110",
    'E': "11111 10000 10000 11110 10000 10000 11111", 'F': "11111 10000 10000 11110 10000 10000 10000",
    'G': "01111 10000 10000 10011 10001 10001 01111", 'H': "10001 10001 10001 11111 10001 10001 10001",
    'I': "01110 00100 00100 00100 00100 00100 01110", 'J': "00111 00001 00001 00001 00001 10001 01110",
    'K': "10001 10010 10100 11000 10100 10010 10001", 'L': "10000 10000 10000 10000 10000 10000 11111",
    'M': "10001 11011 10101 10101 10001 10001 10001", 'N': "10001 11001 10101 10011 10001 10001 10001",
    'O': "01110 10001 10001 10001 10001 10001 01110", 'P': "11110 10001 10001 11110 10000 10000 10000",
    'Q': "01110 10001 10001 10001 10101 10010 01101", 'R': "11110 10001 10001 11110 10100 10010 10001",
    'S': "01111 10000 10000 01110 00001 00001 11110", 'T': "11111 00100 00100 00100 00100 00100 00100",
    'U': "10001 10001 10001 10001 10001 10001 01110", 'V': "10001 10001 10001 10001 10001 01010 00100",
    'W': "10001 10001 10001 10101 10101 11011 10001", 'X': "10001 10001 01010 00100 01010 10001 10001",
    'Y': "10001 10001 01010 00100 00100 00100 00100", 'Z': "11111 00001 00010 00100 01000 10000 11111",
    '0': "01110 10001 10011 10101 11001 10001 01110", '1': "00100 01100 00100 00100 00100 00100 01110",
    '2': "01110 10001 00001 00010 00100 01000 11111", '3': "11110 00001 00001 01110 00001 00001 11110",
    '4': "00010 00110 01010 10010 11111 00010 00010", '5': "11111 10000 11110 00001 00001 10001 01110",
    '6': "00110 01000 10000 11110 10001 10001 01110", '7': "11111 00001 00010 00100 01000 01000 01000",
    '8': "01110 10001 10001 01110 10001 10001 01110", '9': "01110 10001 10001 01111 00001 00010 01100",
    ' ': "00000 00000 00000 00000 00000 00000 00000", '.': "00000 00000 00000 00000 00000 00100 00100",
    ',': "00000 00000 00000 00000 00100 00100 01000", '!': "00100 00100 00100 00100 00100 00000 00100",
    '?': "01110 10001 00001 00010 00100 00000 00100", ':': "00000 00100 00100 00000 00100 00100 00000",
    '-': "00000 00000 00000 11111 00000 00000 00000", '+': "00000 00100 00100 11111 00100 00100 00000",
    '/': "00001 00001 00010 00100 01000 10000 10000", '(': "00010 00100 01000 01000 01000 00100 00010",
    ')': "01000 00100 00010 00010 00010 00100 01000", '%': "11001 11001 00010 00100 01000 10011 10011",
}
MARKS = {'Ā': ('A', 'm'), 'Ē': ('E', 'm'), 'Ī': ('I', 'm'), 'Ū': ('U', 'm'), 'Č': ('C', 'c'), 'Š': ('S', 'c'),
         'Ž': ('Z', 'c'), 'Ķ': ('K', 'd'), 'Ļ': ('L', 'd'), 'Ņ': ('N', 'd'), 'Ģ': ('G', 'd')}
MARK_ROWS = {'m': {1: "01110"}, 'c': {0: "01010", 1: "00100"}, 'd': {10: "00100", 11: "01000"}}


def glyph_rows(ch):
    base, mark = MARKS.get(ch, (ch, None))
    if base not in FONT:
        raise KeyError(f"the stand-in font has no letter {ch!r}")
    rows = {3 + i: row for i, row in enumerate(FONT[base].split())}
    if mark:
        rows.update(MARK_ROWS[mark])
    return rows


class G:
    def __init__(self, scale):
        self.scale = scale
        self.lo = pygame.Surface((320, 180))
        self.hd = pygame.Surface((320 * scale, 180 * scale), pygame.SRCALPHA)
        self.pal = Pal
        self.offset = (0, 0)
        self._cache = {}

    def begin(self):
        self.hd.fill((0, 0, 0, 0))
        self.offset = (0, 0)

    def shake(self, dx, dy):
        self.offset = (dx, dy)

    def nudge(self, dx, dy):
        self.offset = (self.offset[0] + dx, self.offset[1] + dy)

    def sprite(self, img, x, y, h=None, anchor="center", flip=False, angle=0, alpha=255):
        h = img.get_height() / 4 if h is None else h
        key = (id(img), round(h * self.scale), flip)
        base = self._cache.get(key)
        if base is None:
            k = h * self.scale / img.get_height()
            size = (max(1, round(img.get_width() * k)), max(1, round(h * self.scale)))
            base = img if size == img.get_size() else pygame.transform.smoothscale(img, size)
            if flip:
                base = pygame.transform.flip(base, True, False)
            self._cache[key] = base
        out = pygame.transform.rotate(base, angle) if angle else base
        if alpha < 255:
            out = out.copy()
            out.set_alpha(alpha)
        rect = out.get_rect()
        setattr(rect, anchor, (round(x * self.scale), round(y * self.scale)))
        self.hd.blit(out, rect)

    def text_width(self, s, scale=1):
        return len(s) * 6 * scale - scale

    def text(self, s, x, y, color, scale=1, align="left", shadow=None, layer="lo"):
        s = str(s).upper()
        w = self.text_width(s, scale)
        x = x - w / 2 if align == "center" else x - w if align == "right" else x
        surf, k = (self.lo, 1) if layer == "lo" else (self.hd, self.scale)
        for off, c in (((scale, scale), shadow), ((0, 0), color)):
            if c is None:
                continue
            for i, ch in enumerate(s):
                for gy, row in glyph_rows(ch).items():
                    for gx, bit in enumerate(row):
                        if bit == "1":
                            surf.fill(c, (round((x + off[0] + (i * 6 + gx) * scale) * k), round((y + off[1] + gy * scale) * k),
                                          scale * k, scale * k))
        return w


class Pointer:
    def __init__(self):
        self.x = self.y = self.vx = self.vy = self.speed = 0.0
        self.tracked = False


class Event:
    def __init__(self, action, side=None, strength=1.0, x=None, y=None, x0=None, y0=None, t=0.0):
        self.action, self.kind, self.side, self.strength = action, "fire", side, strength
        self.x, self.y, self.x0, self.y0, self.t = x, y, x0, y0, t


class Inp:
    def __init__(self):
        self.ptr = {"left": Pointer(), "right": Pointer()}
        self.events, self.t, self.frame = [], 0.0, None

    def pointer(self, side=None):
        return self.ptr[side or "right"]

    def fired(self, name):
        return next((e for e in self.events if e.action == name), None)

    def level(self, name):
        return 0.0
    value = held = level

    def down(self, name):
        return False
    up = down


class Player:
    name, slot, best, guest = "VIESIS", 0, None, True


class Ctx:
    W, H, pal = 320, 180, Pal
    NOTES = dict(blip=[(660, .05)], hit=[(330, .03), (165, .06)], miss=[(196, .1), (147, .16)],
                 coin=[(988, .06), (1319, .14)], jump=[(262, .03), (392, .05)],
                 lose=[(220, .12), (165, .12), (110, .25)], fanfare=[(523, .08), (659, .08), (784, .08), (1047, .2)])

    def __init__(self, seed, record, mute):
        self.seed, self.rng, self.record = seed, random.Random(seed), record
        self.players = [Player()]
        self.manifest = tomllib.load(open(os.path.join(HERE, "game.toml"), "rb"))
        self.strings = tomllib.load(open(os.path.join(HERE, "strings.toml"), "rb"))
        self._img, self._snd, self.mute = {}, {}, mute
        self.fx = FX(random.Random(f"fx:{seed}"))

    def t(self, key, **f):
        node = self.strings
        for part in key.split("."):
            node = node[part]
        return node.format(**f)

    def image(self, name):
        if name not in self._img:
            self._img[name] = pygame.image.load(os.path.join(HERE, "assets", name)).convert_alpha()
        return self._img[name]

    def format_score(self, n):
        return self.manifest["score"]["format"].format(n=n, whole=n // 100, cents=n % 100)

    def _play(self, key, make, volume):
        """A sound made from the engine's built-in voices (mono, the same rate as this mixer)."""
        if key not in self._snd:
            self._snd[key] = pygame.mixer.Sound(buffer=to_pcm(make()).tobytes())
        self._snd[key].set_volume(0.5 * volume)
        self._snd[key].play()

    def combo_sound(self, n, volume=0.8):
        if not self.mute and combo_note is not None:
            n = max(1, min(int(n), 11))
            self._play(("@combo", n), lambda: combo_note(n), volume)

    def sound(self, name, volume=1.0, pitch=None):
        if self.mute:
            return
        if name in BUILTIN and (pitch is not None or name not in self.NOTES):
            p = pitch or 1.0
            self._play((name, round(p, 3)), lambda: BUILTIN[name](p), volume)
            return
        if name not in self.NOTES:
            return
        if name not in self._snd:
            notes = self.NOTES[name]
            buf = array.array("h")
            for freq, secs in notes:
                n = int(22050 * secs)
                for i in range(n):
                    buf.append(int((6000 if (i * freq * 2 // 22050) % 2 == 0 else -6000) * (1 - i / n)))
            self._snd[name] = pygame.mixer.Sound(buffer=buf.tobytes())
        self._snd[name].set_volume(0.5 * volume)
        self._snd[name].play()


def load_game():
    spec = importlib.util.spec_from_file_location("tirgus_cirtiens", os.path.join(HERE, "__init__.py"),
                                                  submodule_search_locations=[HERE])
    pkg = importlib.util.module_from_spec(spec)
    sys.modules["tirgus_cirtiens"] = pkg
    spec.loader.exec_module(pkg)
    mod = importlib.import_module("tirgus_cirtiens.game")
    return mod.TirgusCirtiens


class Bot:
    """Plays the game by itself, for previews and tests: strokes once, then chops and kicks."""
    def __init__(self):
        self.x, self.y, self.goal, self.rest = 160.0, 100.0, None, 0.0
        self.stroked = False

    def step(self, rules, dt, events):
        self.rest -= dt
        air = [i for i in rules.items if not i.low and i.y < 100]
        if not self.stroked and rules.state == "play" and air:       # show off the stroking joke first
            it = air[0]
            a = rules.elapsed * 9
            tx, ty = it.x + math.cos(a) * 5, it.y + math.sin(a) * 5
            self.x += (tx - self.x) * min(1, dt * 14)
            self.y += (ty - self.y) * min(1, dt * 14)
            self.stroked = rules.stats["strokes"] > 0
            return
        for it in rules.items:
            if it.low:
                for side, fx in (("left", 135), ("right", 185)):
                    if abs(it.x - fx) < 10:
                        events.append(Event("SPERIENS", side=side))
        if self.goal is None and self.rest <= 0:
            pick = [i for i in air if i.vy > -130 and (i.kind != "bumba" or rules.elapsed % 20 > 17)]
            if pick:
                it = pick[0]
                dx, dy = it.x + it.vx * 0.1 - self.x, it.y + it.vy * 0.1 - self.y
                d = math.hypot(dx, dy) or 1
                self.goal = (self.x + dx / d * (d + 34), self.y + dy / d * (d + 34))
        if self.goal:
            dx, dy = self.goal[0] - self.x, self.goal[1] - self.y
            d = math.hypot(dx, dy)
            step = 520 * dt
            if d <= step:
                self.x, self.y, self.goal, self.rest = self.goal[0], self.goal[1], None, 0.1
            else:
                self.x, self.y = self.x + dx / d * step, self.y + dy / d * step


def main():
    ww, wh = (int(v) for v in args.window.split("x"))
    scale = max(1, min(ww // 320, wh // 180))
    pygame.init()
    mute = bool(args.frames)
    if not mute:
        try:
            pygame.mixer.init(22050, -16, 1, 256)
        except pygame.error:
            mute = True
    screen = pygame.display.set_mode((320 * scale, 180 * scale))
    pygame.display.set_caption("Tirgus cirtiens")
    pygame.mouse.set_visible(False)
    g = G(scale)
    cls = load_game()
    clock = pygame.time.Clock()
    record, seed = None, args.seed if args.seed is not None else random.randrange(10 ** 6)
    frame_no = 0

    while True:
        ctx = Ctx(seed, record, mute)
        game, inp, bot = cls(), Inp(), Bot()
        game.start(ctx)
        result, last, sp, after = None, None, 0.0, 0
        while True:
            dt = 1 / 60 if args.frames else min(0.05, clock.tick(60) / 1000)
            inp.events = []
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT or ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                    return
                if ev.type == pygame.KEYDOWN and ev.key in (pygame.K_a, pygame.K_LEFT):
                    inp.events.append(Event("SPERIENS", side="left"))
                if ev.type == pygame.KEYDOWN and ev.key in (pygame.K_d, pygame.K_RIGHT):
                    inp.events.append(Event("SPERIENS", side="right"))
                if ev.type == pygame.KEYDOWN and ev.key == pygame.K_RETURN and result:
                    result = "again"
            if result == "again":
                break
            if args.bot:
                bot.step(game.rules, dt, inp.events)
                mx, my = bot.x, bot.y
            else:
                px, py = pygame.mouse.get_pos()
                mx, my = px / scale, py / scale
            p = inp.pointer("right")
            if last is not None:
                p.vx, p.vy = (mx - last[0]) / dt, (my - last[1]) / dt
                sp = sp * 0.5 + 0.5 * math.hypot(p.vx, p.vy) / ARM
            p.x, p.y, p.speed, p.tracked = mx, my, sp, True
            last = (mx, my)
            inp.t += dt
            ctx.fx.update(dt)
            if not result and not ctx.fx.frozen:        # hit-stop: the game holds still for a beat
                res = game.update(dt, inp)
                if res:
                    result = res
                    record = max(record or 0, res.score)
                    print("score", ctx.format_score(res.score), res.title, res.detail)
            g.begin()
            game.draw(g)
            ctx.fx.draw(g)
            if result:
                g.text(result.title or "", 160, 112, Pal.amber, scale=2, align="center", shadow=Pal.balsam, layer="hd")
                g.text("VĒLREIZ: ENTER", 160, 140, Pal.plaster, align="center", shadow=Pal.balsam, layer="hd")
            ox, oy = (round(v * scale) for v in g.offset)
            screen.fill(Pal.balsam)
            screen.blit(pygame.transform.scale(g.lo, screen.get_size()), (ox, oy))
            screen.blit(g.hd, (ox, oy))
            pygame.display.flip()
            frame_no += 1
            if args.frames and frame_no % args.every == 0:
                os.makedirs(args.frames, exist_ok=True)
                pygame.image.save(screen, os.path.join(args.frames, f"f{frame_no:05d}.png"))
            if args.seconds and frame_no / 60 >= args.seconds:
                return
            after = after + 1 if result else 0
            if args.frames and after > 150:
                return


if __name__ == "__main__":
    main()
