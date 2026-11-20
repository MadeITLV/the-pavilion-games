# Uz kortočkām

Hold a deep squat by the Central Market and crack sunflower seeds. Plug-in for the shared engine (contract version 1).

Run it: `python engine/run.py --game uz-kortockam`. With the keyboard stand-in: hold Down to squat, M cracks a seed, Q / E lean for the tram, V shoos the pigeons, let go of Down to stand for the babushka.

- `rules.py` holds every rule and number, with no engine in it. Tune the game there.
- `game.py` is the engine wrapper and all the drawing.
- `tools/make_assets.py` redraws the sprites in `assets/`. `tools/test_rules.py` tests the rules (`python -m pytest tools`).
- `preview/` has screenshots made with a stand-in for the engine, so the font differs from the real one.

Score is seeds times whole seconds held. Lives are the four stripes on the tracksuit.
