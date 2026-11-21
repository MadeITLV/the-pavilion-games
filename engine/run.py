#!/usr/bin/env python3
"""Launcher for the retro-body games engine. See README.md."""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)


def parse(argv=None):
    p = argparse.ArgumentParser(description="Retro-body games engine")
    p.add_argument("--game", help="run one game directly as a guest, e.g. tirgus-cirtiens")
    p.add_argument("--input", default="keyboard", choices=["keyboard", "replay", "realsense", "webcam"])
    p.add_argument("--replay", help="recorded session to play back (implies --input replay)")
    p.add_argument("--record", help="write every camera frame to this file")
    p.add_argument("--noise", choices=["good", "normal", "bad", "webcam", "room"],
                   help="spoil the keyboard puppet or a replay the way a camera would (jitter, "
                        "dropped frames, delay), to try a game against a rough picture")
    p.add_argument("--games", default=os.path.join(ROOT, "games"), help="folder that holds the games")
    p.add_argument("--data", default=os.path.join(ROOT, "data"), help="folder for scores and profiles")
    p.add_argument("--window", default=None,
                   help="play in a window of this size, e.g. 1280x720, instead of full screen")
    p.add_argument("--windowed", action="store_true", help="play in a 1280x720 window, not full screen")
    p.add_argument("--fullscreen", action="store_true", default=None,
                   help="full screen (the default, except with --window/--windowed or no display)")
    p.add_argument("--display", type=int, default=None,
                   help="full screen on this display: 0 is the first; default the biggest one, "
                        "so an external monitor wins over a laptop's own screen")
    p.add_argument("--render-scale", type=int, default=None,
                   help="full screen: draw at no more than 320xN by 180xN and let the graphics card "
                        "enlarge it to the screen (default 4; try 3 if the frame rate is low)")
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("--practice", action="store_true", help="with --game: show the practice screen first")
    p.add_argument("--players", type=int, default=1, choices=[1, 2],
                   help="with --game: 2 waits for a second body and starts a two-player round")
    p.add_argument("--mute", action="store_true")
    p.add_argument("--kiosk", action="store_true",
                   help="for an unattended installation: full screen, no mouse pointer, Esc does not "
                        "quit (Ctrl+Q does), idle players are let go, the program restarts after a crash")
    p.add_argument("--turn-rounds", type=int, default=3,
                   help="rounds after which a player is asked to make room when others are waiting")
    p.add_argument("--one-player", action="store_true",
                   help="one player only: nobody is invited to join, everyone else is a bystander "
                        "(by default a second person can join for the games that allow two)")
    p.add_argument("--two-players", action="store_true", help=argparse.SUPPRESS)   # the default now
    p.add_argument("--no-replay", action="store_true",
                   help="do not replay the round's best moment before the result")
    p.add_argument("--no-journal", action="store_true", help="do not write the play journal in data/log")
    p.add_argument("--crt", default="soft", choices=["soft", "off"],
                   help="faint scanlines and vignette over the picture, or clean pixels")
    p.add_argument("--no-music", action="store_true", help="sound effects but no music")
    p.add_argument("--check", action="store_true", help="load and validate every game, then exit")
    p.add_argument("--debug", action="store_true",
                   help="open with the camera debugging view on (F2 toggles it)")
    p.add_argument("--ghosts", default="menu", choices=["menu", "always", "off"],
                   help="see-through figures of the people in view: in the menu screens, "
                        "in games too, or never (F3 switches)")
    p.add_argument("--realsense-report", action="store_true",
                   help="test the RealSense step by step and save realsense-report.txt")
    p.add_argument("--versions", action="store_true", help="print Python, pygame and SDL versions")
    p.add_argument("--body", type=float, default=1.0, help="keyboard puppet size, 1.0 = 1.75 m tall")
    p.add_argument("--model", default="auto",
                   help="pose model for realsense/webcam input: auto (the biggest that keeps up), "
                        "or a name such as yolo26s-pose.pt or yolo11n-pose.pt")
    p.add_argument("--camera", default="0",
                   help="camera for --input webcam: a number, or part of its name (see --list-cameras)")
    p.add_argument("--list-cameras", action="store_true", help="list the cameras by number and name, then exit")
    p.add_argument("--device", default=None, help="torch device for the pose model: cpu, mps, cuda")
    a = p.parse_args(argv)
    explicit_window = a.window is not None or a.windowed
    try:
        w, h = (a.window or "1280x720").lower().split("x")
        a.window = (int(w), int(h))
    except ValueError:
        p.error("--window must look like 1280x720")
    if a.fullscreen is None:          # full screen unless a window was asked for, or there is no screen
        a.fullscreen = not explicit_window and os.environ.get("SDL_VIDEODRIVER") != "dummy"
    if a.replay:
        a.input = "replay"
    if a.kiosk:
        a.fullscreen = True
    return a


def check(args):
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    import pygame
    pygame.display.init()
    pygame.display.set_mode((320, 180))
    from rbg.loader import discover
    specs, errors = discover(args.games)
    for s in specs:
        print(f"ok    {s.id}: {s.title}, actions {sorted((s.controls.get('actions') or {}))}, "
              f"score like {s.format_score(1234)!r}")
    for e in errors:
        print("FAIL ", e)
    return 1 if errors else 0


def make_source(args):
    if args.input == "keyboard":
        from rbg.sources.keyboard import KeyboardSource
        return KeyboardSource(args.body)
    if args.input == "replay":
        if not args.replay:
            raise SystemExit("--input replay needs --replay FILE")
        from rbg.sources.replay import ReplaySource
        return ReplaySource(args.replay)
    from rbg.sources.camera import CameraSource
    return CameraSource(depth=(args.input == "realsense"), model=args.model,
                        camera=args.camera, device=args.device,
                        models_dir=os.path.join(args.data, "models"))


def run_kiosk(App, args, source, max_restarts=5, window_s=600.0, pause_s=2.0):
    """Keep the cabinet running: a crash is written to data/crash.log and the shell
    starts again with the same camera. Five crashes in ten minutes and it gives up,
    because then something is really wrong."""
    import time
    import traceback
    crashes = []
    while True:
        app = None
        try:
            app = App(args, source)
            app.run()
            return 0
        except (KeyboardInterrupt, SystemExit):
            raise
        except Exception:
            now = time.time()
            crashes = [t for t in crashes if now - t < window_s] + [now]
            os.makedirs(args.data, exist_ok=True)
            with open(os.path.join(args.data, "crash.log"), "a", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S") + "\n" + traceback.format_exc() + "\n")
            traceback.print_exc()
            if app is not None:
                try:
                    app.journal.write("crash", error=traceback.format_exc().strip().splitlines()[-1])
                    app.store.close()
                except Exception:
                    pass
            if len(crashes) > max_restarts:
                print("too many crashes, giving up; see", os.path.join(args.data, "crash.log"),
                      file=sys.stderr)
                return 1
            time.sleep(pause_s)


def pygame_ok():
    """Plain pygame and pygame-ce share the 'pygame' folder. Removing one after the
    other was installed leaves a 'pygame' with no insides. Say how to fix that."""
    try:
        import pygame
        if hasattr(pygame, "init"):
            return
        why = "pygame is installed but broken (pygame and pygame-ce were mixed)"
    except ImportError as e:
        why = f"pygame cannot be imported ({e})"
    raise SystemExit(f"{why}. Fix it with:\n"
                     "    uv pip uninstall pygame pygame-ce\n"
                     "    uv sync --reinstall-package pygame-ce\n"
                     "  (add --extra camera or --extra realsense to the sync if you use them)")


def main(argv=None):
    args = parse(argv)
    import faulthandler
    faulthandler.enable()        # if a native library crashes, say where
    if args.versions:
        import platform
        import pygame
        print("python", platform.python_version(), platform.platform())
        print("pygame", pygame.version.ver, "ce" if getattr(pygame, "IS_CE", False) else "",
              "SDL", pygame.get_sdl_version())
        return 0
    if args.list_cameras:
        from rbg.sources import cameras
        try:
            import cv2
        except ImportError:
            cv2 = None
        return cameras.report(cv2)
    if args.realsense_report:
        from rbg.sources import rsdiag
        return rsdiag.report()
    pygame_ok()
    if args.check:
        return check(args)
    from rbg.app import App
    source = make_source(args)
    if args.noise and args.input in ("keyboard", "replay"):
        from rbg.sources.noisy import NoisySource
        source = NoisySource(source, args.noise)
    if not args.kiosk:
        App(args, source).run()
    else:
        run_kiosk(App, args, source)
    if args.input == "realsense" and sys.platform == "darwin":
        # librealsense's own shutdown can crash on macOS. Everything is saved by now.
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(0)
    return 0


if __name__ == "__main__":
    sys.exit(main())
