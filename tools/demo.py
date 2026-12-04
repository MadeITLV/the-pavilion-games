#!/usr/bin/env python3
"""Record a short GIF of a game being played, for the README.

    uv run tools/demo.py pedejais-tramvajs --from 4 --to 14 --out docs/media
    uv run tools/demo.py rita-rosme --players 2 --from 8 --to 18

Runs the real engine headless with the keyboard puppet (and a second puppet in a
two-player round). A small pilot per game reads the round's state and works the
puppets' keys, so every move goes through the same detectors as a body would.
The pilots are crude: they play well enough to show the game, not to win it.
Each frame has a panel on the left with the puppets' bodies and the move they make
(--no-body leaves it out).
Needs ffmpeg on the PATH for the GIF.
"""
import argparse
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "engine"))

import pygame  # noqa: E402

FPS = 60


class Hands:
    """Keys of one puppet: hold, release, tap, and a tap's release on a later tick."""

    def __init__(self, puppet):
        self.p = puppet
        self.held = set()
        self.timers = {}

    def hold(self, k, on=True):
        if on and k not in self.held:
            self.held.add(k)
            self.p.key(k, True)
        elif not on and k in self.held:
            self.held.discard(k)
            self.p.key(k, False)

    def only(self, keys):
        for k in list(self.held):
            if k not in keys:
                self.hold(k, False)
        for k in keys:
            self.hold(k)

    def tap(self, k):
        self.p.key(k, True)
        self.p.key(k, False)

    def every(self, name, secs, t):
        """True once every `secs` seconds (per name)."""
        if t >= self.timers.get(name, 0.0):
            self.timers[name] = t + secs
            return True
        return False


K = pygame


# ---------------------------------------------------------------- pilots
def tramvajs(app, hands, t, rng):
    from importlib import import_module
    g = app.game
    s = g.s
    rules = sys.modules[type(g).__module__.rsplit(".", 1)[0] + ".rules"]
    h = hands[0]
    jump = squat = False
    for ob in s.obstacles:
        typ, width, height, extra, _ = rules.KINDS[ob.kind]
        v = s.speed + extra
        ahead = ob.x + 3 - (rules.HARE_X + rules.HARE_HALF)
        behind = ob.x + width - 3 - (rules.HARE_X - rules.HARE_HALF)
        if behind < 0 or ob.hit:
            continue
        if typ == "g":
            air = 2 * rules.JUMP_V / rules.GRAVITY
            lead = (air - (width + 2 * rules.HARE_HALF) / v) / 2 + 0.02 + 0.12
            if 0 < ahead / v <= lead and s.alt <= 0:
                jump = True
        elif ahead / v < 0.4:
            squat = True
    h.hold(K.K_DOWN, squat)
    h.hold(K.K_t, not squat and s.phase in ("run", "stop"))
    if jump and h.every("jump", 0.6, t):
        h.tap(K.K_SPACE)


def balodis(app, hands, t, rng):
    g = app.game
    r = g.r
    core = sys.modules[type(g).__module__.rsplit(".", 1)[0] + ".core"]
    h = hands[0]
    ahead = [q for q in r.gates if q.x + q.w > core.PIGEON_X - 8]
    target = (ahead[0].top + ahead[0].wires) / 2 if ahead and ahead[0].x < core.PIGEON_X + 110 else 80.0
    for gl in r.gulls:
        if 0 < gl.x - core.PIGEON_X < 130:
            up = gl.y - 26 > 20 and (r.y <= gl.y or gl.y > 100)
            target = gl.y - 26 if up else gl.y + 26
            break
    if (not r.started or r.y + r.vy * 0.25 > target + 4) and h.every("flap", 0.4, t):
        h.tap(K.K_f)
    h.hold(K.K_DOWN, r.fat >= 4 and int(t * 2) % 7 == 0)


ROSME_KEYS = {"AUGSA": ("hold", K.K_u, 0.45), "SASIT": ("tap", K.K_c, 0.55), "SVERIES": ("sway", None, 0.7),
              "LEC": ("tap", K.K_SPACE, 0.7), "TUPIES": ("hold", K.K_DOWN, 0.6), "SKRIEN": ("keep", K.K_t, 0),
              "SPER": ("kick", None, 0.5), "VICINI": ("tap", K.K_f, 0.6), "STARKIS": ("keep", K.K_z, 0),
              "MIERA": ("keep", None, 0)}


def rosme(app, hands, t, rng):
    r = app.game.round
    for i, h in enumerate(hands):
        key = r.key if r.phase in ("WORK", "FREE") else None
        if key == "BRIVA":
            key = ("LEC", "TUPIES", "SPER", "VICINI")[int(t / 2.5 + i) % 4]
        if key is None or t - getattr(h, "since", 0) < 0.3 + 0.25 * i:      # a moment to react
            if key is None:
                h.since = t
            h.only([])
            continue
        kind, k, gap = ROSME_KEYS[key]
        gap *= 1.0 + 0.15 * i
        if kind == "keep":
            h.only([k] if k else [])
        elif kind == "hold":
            phase = (t / gap + i * 0.3) % 2
            h.only([k] if phase < 1 else [])
        elif kind == "sway":
            phase = (t / gap + i * 0.5) % 2
            h.only([K.K_q] if phase < 1 else [K.K_e])
        elif kind == "kick":
            h.only([])
            if h.every("kick", gap, t):
                h.side = not getattr(h, "side", False)
                h.tap(K.K_a if h.side else K.K_d)
        else:
            h.only([])
            if h.every(key, gap, t):
                h.tap(k)


SARDZE_KEYS = {"MIERA": [], "ROKAS_AUGSA": [K.K_u], "ROKAS_SANOS": [K.K_g], "TUPIENS": [K.K_DOWN],
               "SVERIES_L": [K.K_q], "SVERIES_R": [K.K_e], "SALUTS": [], "STARKIS": [K.K_z]}


def sardze(app, hands, t, rng):
    g = app.game
    for i, (h, side) in enumerate(zip(hands, g.sides)):
        r = side.round if hasattr(side, "round") else g.round
        pose = r.pose
        on = (r.phase == "CALL" and r.t > 0.6 + 0.3 * i) or r.phase == "HOLD"
        h.only(SARDZE_KEYS.get(pose, []) if on else [])
        if on and pose == "SALUTS" and h.every("salute", 0.35, t):
            h.p.mouth = 0.1


BONES = [("l_shoulder", "r_shoulder"), ("l_hip", "r_hip"), ("l_shoulder", "l_hip"), ("r_shoulder", "r_hip"),
         ("l_shoulder", "l_elbow"), ("l_elbow", "l_wrist"), ("r_shoulder", "r_elbow"), ("r_elbow", "r_wrist"),
         ("l_hip", "l_knee"), ("l_knee", "l_ankle"), ("r_hip", "r_knee"), ("r_knee", "r_ankle")]


def doing(pup):
    """What the puppet's body is doing now, in the games' own words."""
    k = pup.keys
    if pup.jump_t is not None:
        return "LĒC"
    if pup.flap:
        return "VICINI"
    if pup.clap is not None:
        return "SIT PLAUKSTAS"
    if any(v is not None for v in pup.kick.values()):
        return "SPER"
    if pup.mouth is not None:
        return "SALŪTS"
    if pup.squat > 0.3:
        return "TUPIES"
    if pygame.K_u in k:
        return "ROKAS AUGŠĀ"
    if pygame.K_g in k:
        return "ROKAS SĀNOS"
    if abs(pup.lean) > 0.3:
        return "SVERIES"
    if pup.one_leg > 0.3:
        return "STĀRĶIS"
    if pup.run_ph is not None:
        return "SKRIEN"
    return ""


def body_panel(puppets, colours, w, h):
    """The people in front of the camera: each puppet's pose as a figure on a
    dark floor, so the GIF shows the body move that the game is reacting to."""
    panel = pygame.Surface((w, h))
    panel.fill((22, 24, 32))
    floor = h * 0.80
    pygame.draw.line(panel, (70, 74, 90), (w * 0.06, floor), (w * 0.94, floor), max(1, h // 120))
    scale = h * 0.33                                  # pixels per metre: a 1.75 m body fills the height
    n = len(puppets)
    font = pygame.font.Font(None, max(14, h // 13))
    big = pygame.font.Font(None, max(16, h // 9))
    for i, (pup, col) in enumerate(zip(puppets, colours)):
        b = pup.body()
        j = b.joints
        cx = w * (i + 0.5) / n

        def at(name):
            """Metres to pixels, the floor at y = -1. Seen a little from the side, so a knee
            or a hand that comes toward the camera (squat, kick, grab) shows."""
            x, y, z = j[name]
            return (cx + (x - pup.home_x - (z - pup.z) * 0.6) * scale, floor - (y + 1.0) * scale)
        thick = max(3, round(h * 0.035))
        for a, c in BONES:
            pygame.draw.line(panel, col, at(a), at(c), thick)
        for name in j:
            if name.endswith(("wrist", "ankle", "knee", "elbow")):
                pygame.draw.circle(panel, col, at(name), thick * 0.6)
        head = at("nose")
        pygame.draw.circle(panel, col, (head[0], head[1] - scale * 0.04), scale * 0.11)
        label = font.render("SPĒLĒTĀJS" if n == 1 else f"{i + 1}. SPĒLĒTĀJS", True, (150, 154, 170))
        panel.blit(label, label.get_rect(midtop=(cx, h * 0.03)))
        move = big.render(doing(pup), True, col)
        room = w / n * 0.94
        if move.get_width() > room:
            move = pygame.transform.smoothscale(move, (room, move.get_height() * room / move.get_width()))
        panel.blit(move, move.get_rect(midtop=(cx, floor + h * 0.04)))
    return panel


PILOTS = {"pedejais-tramvajs": tramvajs, "jumta-balodis": balodis, "rita-rosme": rosme, "goda-sardze": sardze}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("game", choices=sorted(PILOTS))
    p.add_argument("--players", type=int, default=1, choices=[1, 2])
    p.add_argument("--from", dest="t0", type=float, default=4.0, help="seconds into the round")
    p.add_argument("--to", dest="t1", type=float, default=14.0)
    p.add_argument("--fps", type=int, default=15)
    p.add_argument("--width", type=int, default=640)
    p.add_argument("--seed", default="3")
    p.add_argument("--ghosts", default="off", choices=["menu", "always", "off"])
    p.add_argument("--out", default=os.path.join(tempfile.gettempdir(), "demo"))
    p.add_argument("--name", help="file name without .gif (default: game, with -2p for two players)")
    p.add_argument("--keep-frames", action="store_true")
    p.add_argument("--no-body", action="store_true", help="leave out the panel with the players' bodies")
    a = p.parse_args()

    import run
    from rbg.app import App
    from rbg.sources.keyboard import KeyboardSource
    args = run.parse(["--mute", "--data", tempfile.mkdtemp(), "--games", os.path.join(ROOT, "games"),
                      "--seed", a.seed, "--game", a.game, "--players", str(a.players), "--ghosts", a.ghosts])
    src = KeyboardSource()
    app = App(args, src)
    pygame.mouse.get_focused = lambda: False

    def go(seconds, events=()):
        for i in range(max(1, round(seconds * FPS))):
            app.step(1 / FPS, events if i == 0 else ())

    def key(name):
        return pygame.event.Event(pygame.KEYDOWN, key=getattr(pygame, "K_" + name), unicode="")

    if a.players == 2:
        go(0.5)
        go(0.5, [key("o")])
        go(0.5, [key("i")])
    waited = 0.0
    while app.state != "play":
        go(0.1)
        waited += 0.1
        if waited > 30:
            sys.exit(f"never reached the round, stuck in {app.state!r}")

    pilot = PILOTS[a.game]
    hands = [Hands(src.puppet)] + ([Hands(src.fan)] if a.players == 2 else [])
    rng = random.Random(int(a.seed))
    frames = tempfile.mkdtemp(prefix="demo-frames-")
    every = FPS // a.fps
    n, tick = 0, 0
    while tick / FPS < a.t1:
        t = tick / FPS
        if app.state == "play" and app.game is not None:
            pilot(app, hands, t, rng)
        app.step(1 / FPS, ())
        tick += 1
        if t >= a.t0 and tick % every == 0:
            w, h = app.window.get_size()
            gh = round(a.width * h / w)
            small = pygame.transform.smoothscale(app.window, (a.width, gh))
            if not a.no_body:
                pw = round(gh * (0.6 if a.players == 1 else 1.0))
                frame = pygame.Surface((a.width + pw, gh))
                frame.blit(body_panel([x.p for x in hands], [app.player_color(i) for i in range(len(hands))], pw, gh),
                           (0, 0))
                frame.blit(small, (pw, 0))
                small = frame
            pygame.image.save(small, os.path.join(frames, f"{n:05d}.png"))
            n += 1
    print("state at the end:", app.state)

    os.makedirs(a.out, exist_ok=True)
    name = a.name or (a.game + ("-2p" if a.players == 2 else ""))
    gif = os.path.join(a.out, name + ".gif")
    graph = (f"fps={a.fps},split[a][b];[a]palettegen=max_colors=128:stats_mode=diff[p];"
             "[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", str(a.fps), "-i",
                    os.path.join(frames, "%05d.png"), "-filter_complex", graph, "-loop", "0", gif], check=True)
    print(gif, f"{os.path.getsize(gif) / 1e6:.1f} MB, {n} frames")
    if a.keep_frames:
        print("frames in", frames)
    else:
        shutil.rmtree(frames)


if __name__ == "__main__":
    main()
