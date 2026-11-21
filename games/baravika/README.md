# Baravika

The calm one: walk a pine forest, sidestep to line up with a mushroom, squat to pick it.
An engine plug-in (contract version 1, see `../../engine/README.md`).

## Play

    python engine/run.py --game baravika      # through the shared engine
    python games/baravika/preview.py          # stand-alone preview, needs only pygame

Keys: Left/Right step a lane, hold Down to squat, hold B for both hands low.

## Rules

- A day in the forest is 60 seconds and has a norm of good mushrooms (6 on the first day, 6 more every day after). Meet it and the basket goes to the cellar, +2 jars, and the next day the walk is faster. Miss it and the trip is over. There is no last day. A basket that holds 30 mushrooms goes to the cellar at once (GROZS PILNS, +2 jars).
- Baravika is 1 jar. Gailenes come three to a squat, 0,6 jars. The score is stored in tenths of a jar.
- Every 2 jars' worth in the basket is put away in the cellar and is safe. Mušmire empties the basket (not the cellar), then for 5 seconds left and right are swapped, the pines sway and the mushrooms have faces.
- A tārpaina baravika shows a waving worm as it gets close. Picking it scores nothing.
- Omīte goes for every third to fifth good mushroom. Pick it within a second or she takes it. On the end card she always has one jar more than you.
- Alnis stands in a lane for 5 to 9 seconds. Nothing can be picked there until it leaves.
- A boot, a cassette or a 5 santīmi coin sometimes sits in the moss. Worth nothing, listed at the end.
- Once a round a giant baravika stops the forest. Squat deep (no hands or feet need to be in view), hold on until the bar fills (TURI!), then stand up (CELIES!). Standing early drops it. It is worth 5 jars and a fly agaric cannot take it.

## Files

- `core.py`: the rules, pure Python, no engine imports. All tuning numbers are at the top.
- `game.py`: the thin engine adapter. `game.toml`, `controls.toml`, `strings.toml`: manifest, moves, Latvian text.
- `make_assets.py`: redraws the sprites in `assets/`.
- `test_core.py`: rule checks, run from `games/` with `python3 -m baravika.test_core`.
- `preview.py`: stand-in runner used until the engine was ready. `--bot --shots DIR` plays a headless round.
- `screens/`: two screenshots from a self-played round.
