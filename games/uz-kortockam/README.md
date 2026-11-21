# Uz kortočkām

Hold a deep squat by the Central Market and crack sunflower seeds. Plug-in for the shared engine (contract version 1).

Run it: `python engine/run.py --game uz-kortockam`. With the keyboard stand-in: hold Down to squat, M cracks a seed, Q / E lean for the tram, V shoos the pigeons, let go of Down to stand for the babushka.

- `rules.py` holds every rule and number, with no engine in it. Tune the game there.
- `game.py` is the engine wrapper and all the drawing.
- `tools/make_assets.py` redraws the sprites in `assets/`. `tools/test_rules.py` tests the rules (`python -m pytest tools`).
- `preview/` has screenshots taken from a scripted round in the real engine with the keyboard stand-in.

Score is seeds times whole seconds held. Every 90 seconds the market closes with a bonus and the night market opens with events closer together; only running out of stripes ends it. Lives are the four stripes on the tracksuit.
