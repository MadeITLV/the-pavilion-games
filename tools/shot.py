#!/usr/bin/env python3
"""Headless screenshots of a game, for checking a change without a screen.

    uv run tools/shot.py tirgus-cirtiens --at 4 9 --out /tmp/shots
    uv run tools/shot.py tirgus-cirtiens --at 3 --poke "app.game.rules.time_left = 8.2" --then 2

Runs the real engine with the keyboard puppet and no keys pressed, saves one PNG
per time in --at (seconds into the round). --poke runs a line of Python after the
last --at time with `app` (the engine App, so `app.game` is the game object) in
scope, then --then seconds later one more picture is saved. --keys holds keys for
the whole run, e.g. --keys DOWN. --players 2 starts a two-player round.
"""
import argparse
import os
import sys
import tempfile

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "engine"))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("game")
    p.add_argument("--at", type=float, nargs="+", default=[3.0])
    p.add_argument("--poke", action="append", default=[])
    p.add_argument("--then", type=float, default=1.0)
    p.add_argument("--keys", nargs="*", default=[])
    p.add_argument("--seed", default="1")
    p.add_argument("--players", type=int, default=1, choices=[1, 2], help="2 brings a second puppet in")
    p.add_argument("--out", default=os.path.join(tempfile.gettempdir(), "shots"))
    a = p.parse_args()

    import pygame
    import run
    from rbg.app import App
    from rbg.sources.keyboard import KeyboardSource
    args = run.parse(["--mute", "--data", tempfile.mkdtemp(), "--games", os.path.join(ROOT, "games"),
                      "--seed", a.seed, "--game", a.game, "--players", str(a.players)])
    app = App(args, KeyboardSource())
    pygame.mouse.get_focused = lambda: False
    os.makedirs(a.out, exist_ok=True)

    def go(seconds, events=()):
        for i in range(max(1, round(seconds * 60))):
            app.step(1 / 60, events if i == 0 else ())

    def save(tag):
        path = os.path.join(a.out, f"{a.game}-{tag}.png")
        pygame.image.save(app.window, path)
        print(path, app.state)

    def key(name):
        return pygame.event.Event(pygame.KEYDOWN, key=getattr(pygame, "K_" + name), unicode="")

    if a.players == 2:                       # O: a second person walks in, I: they step into the play area
        go(0.5)
        go(0.5, [key("o")])
        go(0.5, [key("i")])
    waited = 0.0
    while app.state != "play":
        go(0.1)
        waited += 0.1
        if waited > 30:
            sys.exit(f"never reached the round, stuck in {app.state!r}")
    go(0.05, [key(k) for k in a.keys])
    t = 0.0
    for at in sorted(a.at):
        go(at - t)
        t = at
        save(f"{at:g}s")
    for n, line in enumerate(a.poke):
        exec(line, {"app": app, "pygame": pygame})
        go(a.then)
        save(f"poke{n + 1}")


if __name__ == "__main__":
    main()
