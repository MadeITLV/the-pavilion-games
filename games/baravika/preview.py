"""Stand-alone preview of Baravika, for trying the game before the shared engine
is ready. It fakes just enough of the engine (rbg) to run game.py unchanged.
Once engine/run.py works, use that instead:  python engine/run.py --game baravika

    python3 preview.py                 play with the keyboard
    python3 preview.py --seed 7
    python3 preview.py --bot --shots DIR    headless self-play, saves screenshots

Keys (same as the engine's stand-in): Left/Right step a lane, hold Down to squat,
hold B for both hands low, Esc quits, Enter plays again.
"""
import argparse
import importlib
import os
import random
import sys
import tomllib
import types

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 320, 180


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--bot", action="store_true")
    ap.add_argument("--shots", default=None)
    ap.add_argument("--scale", type=int, default=4)
    ap.add_argument("--every", type=int, default=300)
    ap.add_argument("--greedy", action="store_true", help="bot picks everything")
    a = ap.parse_args()
    if a.shots:
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    import pygame
    pygame.init()
    K = a.scale
    screen = pygame.display.set_mode((W * K, H * K))
    pygame.display.set_caption("Baravika (priekšskatījums)")

    # the shared effects module, if the engine is next door
    FX = None
    try:
        sys.path.insert(0, os.path.join(HERE, "..", "..", "engine"))
        from rbg.juice import FX
    except Exception:
        pass

    # ---- a very small stand-in for the engine package ----
    rbg = types.ModuleType("rbg")

    class Game:
        pass

    class Result:
        def __init__(self, score, detail=None, title=None):
            self.score, self.detail, self.title = score, detail or {}, title
    rbg.Game, rbg.Result = Game, Result
    sys.modules["rbg"] = rbg

    with open(os.path.join(HERE, "strings.toml"), "rb") as f:
        strings = tomllib.load(f)
    images = {}

    class Pal:
        balsam = (30, 26, 28); daugava = (36, 54, 79); tram = (63, 111, 168)
        carmine = (158, 43, 53); brick = (200, 85, 61); amber = (226, 163, 58)
        verdigris = (95, 168, 143); concrete = (142, 140, 132); plaster = (239, 230, 207)
        white = (255, 255, 255)

    class Ctx:
        W, H, pal = W, H, Pal
        record = None
        players = [types.SimpleNamespace(name="VIESIS", slot=0, best=None, guest=True)]

        def __init__(self, seed):
            self.seed, self.rng = seed, random.Random(seed)
            self.fx = FX(random.Random(f"fx:{seed}")) if FX else NoFX()

        def t(self, key, **kw):
            node = strings
            for part in key.split("."):
                node = node[part]
            return node.format(**kw) if kw else node

        def image(self, name):
            if name not in images:
                images[name] = pygame.image.load(os.path.join(HERE, "assets", name)).convert_alpha()
            return images[name]

        def sound(self, name, volume=1.0, pitch=None):
            pass

        def combo_sound(self, n, volume=0.8):
            pass

    class NoFX:
        """Swallows every effect call when the engine is not around."""
        def bump_scale(self, name="score", base=1.0, *a, **kw):
            return base

        def combo(self, *a, **kw):
            return 1

        def __getattr__(self, name):
            return lambda *a, **kw: None

    fonts, scaled = {}, {}

    class G:
        scale, pal = K, Pal

        def __init__(self):
            self.lo = pygame.Surface((W, H))
            self.hd = pygame.Surface((W * K, H * K), pygame.SRCALPHA)
            self.off = (0, 0)

        def nudge(self, dx, dy):
            self.off = (self.off[0] + dx, self.off[1] + dy)

        def sprite(self, img, x, y, h=None, anchor="center", flip=False, angle=0, alpha=255):
            hpx = max(1, round((h if h else img.get_height() / 4) * K))
            key = (id(img), hpx, flip)
            if key not in scaled:
                wpx = max(1, round(img.get_width() * hpx / img.get_height()))
                s = pygame.transform.smoothscale(img, (wpx, hpx))
                scaled[key] = pygame.transform.flip(s, True, False) if flip else s
            s = scaled[key]
            if alpha < 255:
                s = s.copy()
                s.set_alpha(alpha)
            r = s.get_rect()
            setattr(r, anchor, (round(x * K), round(y * K)))
            self.hd.blit(s, r)

        def text(self, s, x, y, color, scale=1, align="left", shadow=None, layer="lo"):
            px = 10 * scale * (K if layer == "hd" else 1)
            if px not in fonts:
                fonts[px] = pygame.font.Font(None, int(px * 1.5))
            img = fonts[px].render(str(s).upper(), layer == "hd", color)
            m = K if layer == "hd" else 1
            r = img.get_rect()
            if align == "center":
                r.midtop = (x * m, y * m)
            elif align == "right":
                r.topright = (x * m, y * m)
            else:
                r.topleft = (x * m, y * m)
            (self.hd if layer == "hd" else self.lo).blit(img, r)
            return r.width / m

    class Inp:
        def __init__(self):
            self.lane, self.squat, self.hands = 0, 0.0, 0.0

        def value(self, n):
            return self.lane if n == "JOSLA" else self.level(n)

        def level(self, n):
            return {"TUPIES": self.squat, "ABAS_ROKAS": self.hands}.get(n, 0.0)

    sys.path.insert(0, os.path.dirname(HERE))
    mod = importlib.import_module(os.path.basename(HERE) + ".game")
    cls = next(v for v in vars(mod).values()
               if isinstance(v, type) and issubclass(v, Game) and v is not Game)

    def new_round(seed):
        game = cls()
        game.start(Ctx(seed))
        return game

    seed = a.seed if a.seed is not None else random.randrange(10 ** 6)
    game, inp, g = new_round(seed), Inp(), G()
    clock = pygame.time.Clock()
    result, frame, down, hands = None, 0, False, False
    while True:
        dt = 1 / 60
        if a.bot:
            down, hands = bot(game.rules, inp, a.greedy)
        else:
            for e in pygame.event.get():
                if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                    return
                if e.type == pygame.KEYDOWN:
                    if e.key == pygame.K_LEFT:
                        inp.lane = max(-1, inp.lane - 1)
                    elif e.key == pygame.K_RIGHT:
                        inp.lane = min(1, inp.lane + 1)
                    elif e.key == pygame.K_RETURN and result:
                        seed += 1
                        game, result = new_round(seed), None
            keys = pygame.key.get_pressed()
            down, hands = keys[pygame.K_DOWN], keys[pygame.K_b]
        inp.squat = max(0.0, min(1.0, inp.squat + (dt / 0.25 if down else -dt / 0.25)))
        inp.hands = 1.0 if hands else 0.0
        fx = game.ctx.fx
        if result is None:
            fx.update(dt)
            if not getattr(fx, "frozen", False):
                result = game.update(dt, inp)
        g.hd.fill((0, 0, 0, 0))
        g.off = (0, 0)
        game.draw(g)
        fx.draw(g)
        ox, oy = round(g.off[0] * K), round(g.off[1] * K)
        screen.fill((0, 0, 0))
        screen.blit(pygame.transform.scale(g.lo, (W * K, H * K)), (ox, oy))
        screen.blit(g.hd, (ox, oy))
        pygame.display.flip()
        frame += 1
        if a.shots and (frame % a.every == 0 or result):
            pygame.image.save(screen, os.path.join(a.shots, f"f{frame:05d}.png"))
        if result and a.bot:
            print("score", result.score, game.format_score(result.score), result.detail)
            return
        if not a.shots:
            clock.tick(60)


def bot(r, inp, greedy=False):
    """Plays sensibly: lines up with the nearest good thing and squats in time."""
    from baravika.core import PICK_FAR, PICK_NEAR, GOOD
    if r.haul:
        return r.haul["progress"] < 1.0, True
    want = [i for i in r.items if i["state"] == "grow" and (greedy or i["kind"] in GOOD + ("milzis",))
            and i["z"] > PICK_NEAR + 0.04 and not r._blocked(i["lane"])]
    if not want:
        return False, False
    it = min(want, key=lambda i: i["z"])
    inp.lane = -it["lane"] if r.trip > 0 else it["lane"]
    ready = it["z"] <= PICK_FAR - 0.06
    if it["kind"] == "milzis":
        return it["z"] <= 0.10, it["z"] <= 0.10
    return ready and inp.squat < 0.9 and r.prev_depth <= r.depth, False


if __name__ == "__main__":
    main()
