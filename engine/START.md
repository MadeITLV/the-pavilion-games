# Starting the games on a Mac

Copy the whole project folder (it holds `engine/`, `games/` and `covers/`) to the Mac, open Terminal in it, then:

```
uv sync
uv run engine/run.py
```

This needs [uv](https://docs.astral.sh/uv/) (`brew install uv`, or
`curl -LsSf https://astral.sh/uv/install.sh | sh`). `uv sync` makes the project's `.venv` with the
right Python and pygame-ce. It also removes plain `pygame` if it was installed there, which clashes
with pygame-ce. Both live in the same `pygame` folder, so that removal can break pygame-ce
(`module 'pygame' has no attribute 'init'`). The engine then tells you this fix:

```
uv pip uninstall pygame pygame-ce
uv sync --reinstall-package pygame-ce
```

## Without the camera

The keyboard and mouse move a puppet that stands in for your body.

1. Hold **U** (both hands up) for two seconds to join.
2. Move the mouse to point, and rest on a game cover for a second to pick it. Enter picks at once.
3. Play. The keys: Space jump, Down squat (hold), Left/Right sidestep, Q/E lean, A/D kick, F/R flap, G glide (hold), mouse = right hand, fast mouse drag = chop, click or X = lunge, M hand to mouth, V wave (hold), B hands low (hold), P step out of view.
4. Esc goes back. F1 shows the skeleton and what the engine detects.

Everyone the camera (or the keyboard puppet) sees is drawn as a see-through figure over the menu
screens: the registered player amber, someone joining green, bystanders grey. **F3** switches
between menu screens only, games too, and off. `--ghosts always` or `--ghosts off` sets it at start.

One game on its own, no menu: `uv run engine/run.py --game tirgus-cirtiens`

## With the camera (first real tests, expect tuning)

```
uv sync --extra camera
uv run engine/run.py --input webcam --debug
```

`webcam` uses the D435 as an ordinary camera (or the Mac's own) and needs nothing else. Start here.

The engine starts in full screen on the biggest display, so a plugged-in external monitor
gets the game. `--display N` picks another (0 is the first), `--windowed` plays in a window,
and `--camera N` picks the camera (on a Mac the built-in one is usually 0 and the D435's
colour camera 1; try 2 if 1 shows the wrong picture):

```
uv run engine/run.py --input webcam --camera 1
```
Stand 2 to 3 m back with your whole body in view, raise both hands for 1.5 seconds to join.

**Which camera.** `uv run engine/run.py --list-cameras` lists the cameras by number and name. Pick
one with `--camera 1` or by part of its name, for example the RealSense's colour camera as a plain
webcam:

```
uv run engine/run.py --input webcam --camera realsense --debug
```

Newer macOS hides external USB cameras from OpenCV, so for those the engine reads the camera
through macOS's own camera interface instead.

**Camera permission on macOS.** The first run asks to use the camera. If it does not ask, or you said no:
System Settings > Privacy & Security > Camera, switch on your terminal app, quit that app fully and reopen it.

For real depth:

```
uv sync --extra realsense
sudo .venv/bin/python engine/run.py --input realsense --debug
```

macOS only lets the RealSense library reach the camera as administrator, hence `sudo`. Under
`sudo` start the `.venv` Python that `uv sync` made, not `uv run`: uv run as administrator can leave
files in `.venv` that only the administrator may change. Without `sudo` the engine says so instead
of crashing. Use a USB 3 port and cable.

**If the RealSense will not start.** The engine now tries four ways of starting it (colour or
infrared picture, two sizes), each in a child process, and uses the first that delivers pictures.
If none does, this tests the camera step by step, prints which call fails and saves
`realsense-report.txt`:

```
sudo .venv/bin/python engine/run.py --realsense-report
```

**First camera start** downloads the pose models and, on a Mac, converts them for the neural
engine. That takes a minute or two once; the terminal says which model it picked and how fast it is.

**Debugging view.** `--debug` opens it, **F2** switches it on and off at any time. It shows the
colour picture, the depth picture (RealSense only), every skeleton the pose model found with its
ID, the frame rate, and for each body its distance, whether it stands in the play zone and whether
its hands are up. The registered player is drawn in amber. A grey line gives how long the pose model
takes per picture (POSE), the colour-to-depth aligning (ALIGN) and the delay from camera to game
(LAG). Every 10 seconds the terminal prints the same with the frame rate. If the camera could not be opened the
view comes up by itself and says why; the full message is also in the terminal.

Add `--fullscreen` for the big screen and `--record session.jsonl` to save a session
(skeleton numbers only, no pictures) so thresholds can be tuned afterwards.

Scores and profiles are kept in `data/rbg.sqlite` next to `engine/`.
