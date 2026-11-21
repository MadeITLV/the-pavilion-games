#!/usr/bin/env python3
"""Screenshots of every shell screen, driven by the keyboard puppet, headless.

    uv run tools/shell_shots.py [OUT_FOLDER]

Saves attract, join, hello, menu, practice, play, pause, result and name entry
as PNGs (1280x720), so menu and onboarding changes can be reviewed without a camera.
"""
import os
import sys
import tempfile

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "engine"))

import pygame  # noqa: E402
import run  # noqa: E402
from rbg.app import App  # noqa: E402
from rbg.sources.keyboard import KeyboardSource  # noqa: E402


def key(k, down=True, uni=""):
    return pygame.event.Event(pygame.KEYDOWN if down else pygame.KEYUP, key=k, unicode=uni)


def main(out):
    os.makedirs(out, exist_ok=True)
    args = run.parse(["--mute", "--data", tempfile.mkdtemp(), "--seed", "1"])
    app = App(args, KeyboardSource())
    pygame.mouse.get_focused = lambda: False
    pup = app.source.puppet
    pup.mouse_hand = None

    def go(seconds, events=()):
        events = list(events)
        for i in range(round(seconds * 60)):
            app.step(1 / 60, events if i == 0 else ())

    def shot(name):
        pygame.image.save(app.window, os.path.join(out, name + ".png"))
        print("saved", name, "state", app.state)

    go(2.0); shot("01-attract")
    go(0.8, [key(pygame.K_u)]); shot("02-joining")
    go(1.0); go(0.1, [key(pygame.K_u, False)])
    go(0.4); shot("03-hello")
    go(3.0); shot("04-menu")
    pup.mouse_hand = "right"
    tile = app.dwell.tiles[0]
    pup.mouse = (tile.rect.centerx, tile.rect.centery)
    go(0.6); shot("04b-menu-hover")
    go(1.2)
    go(0.5); shot("05-practice")
    for _ in range(8):
        if app.state != "practice":
            break
        go(9.0)
    go(1.0); shot("06-play")
    go(0.1, [key(pygame.K_p)]); go(1.5); shot("07-pause")
    go(0.1, [key(pygame.K_p)]); go(0.5)
    from rbg.contract import Result
    app.finish(Result(1234, title=None))
    go(1.5); shot("08-result")
    t = next((t for t in app.dwell.tiles if t.id == "name"), None)
    if t:
        pup.mouse = t.rect.center
        go(3.0)
        go(0.1, [key(pygame.K_a, uni="a"), key(pygame.K_n, uni="n")])
        go(0.5); shot("09-name")
    app.close()


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "shots"))
