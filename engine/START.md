# Starting the games on a Mac

Copy the whole project folder (it holds `engine/`, `games/` and `covers/`) to the Mac, open Terminal in it, then:

```
python3 -m pip install pygame-ce
python3 engine/run.py
```

Python 3.11 or newer is needed (`python3 --version`).

## Without the camera

The keyboard and mouse move a puppet that stands in for your body.

1. Hold **U** (both hands up) for two seconds to join.
2. Move the mouse to point, and rest on a game cover for a second to pick it. Enter picks at once.
3. Play. The keys: Space jump, Down squat (hold), Left/Right sidestep, Q/E lean, A/D kick, F/R flap, G glide (hold), mouse = right hand, fast mouse drag = chop, click or X = lunge, M hand to mouth, V wave (hold), B hands low (hold), P step out of view.
4. Esc goes back. F1 shows the skeleton and what the engine detects.

One game on its own, no menu: `python3 engine/run.py --game tirgus-cirtiens`

## With the camera (first real test, expect tuning)

```
python3 -m pip install -r engine/requirements-camera.txt
python3 engine/run.py --input webcam
```

`webcam` uses the D435 as an ordinary camera (or the Mac's own) and needs nothing else. Start here.
Stand 2 to 3 m back with your whole body in view, raise both hands for 1.5 seconds to join.

For real depth: `python3 -m pip install pyrealsense2-macosx`, then `python3 engine/run.py --input realsense`.
If the camera is not found, try `sudo python3 engine/run.py --input realsense`.

Add `--fullscreen` for the big screen and `--record session.jsonl` to save a session
(skeleton numbers only, no pictures) so thresholds can be tuned afterwards.

Scores and profiles are kept in `data/rbg.sqlite` next to `engine/`.
