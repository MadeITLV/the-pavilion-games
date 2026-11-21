# Tirgus cirtiens

Chop the goods the market tante throws at you. Fast hand cuts, slow hand only
strokes (and the herring purrs). Watermelons and potatoes roll
along the floor: chop them with a low hand. Nothing needs feet. Never hit the svaru bumba.
The round ends only at five goods on the floor (the first seconds forgive every drop,
and a finished order brings a crate back). The score is your bill in lati and santīmi.

The card top left is the customer's order: cut what it shows and the dish pays a
bonus. The last 8 seconds of each market day are a sale: everything pays double and nothing
dropped counts. Then a new day opens with more goods and more kettlebells. There is no last day.

## Play it

With the shared engine (once `engine/run.py` works):

    python engine/run.py --game tirgus-cirtiens

On its own, today:

    pip install pygame-ce
    python games/tirgus-cirtiens/play.py

Mouse is your right hand: drag fast to chop, move slowly to stroke.
Enter plays again, Esc quits.
`play.py --bot` watches the game play itself.

## Files

| File | Holds |
| --- | --- |
| `game.toml`, `controls.toml`, `strings.toml` | manifest, the two moves, every Latvian string |
| `core.py` | all the rules, prices, recipes and tuning numbers. No engine, no pygame |
| `game.py` | the engine plug-in: passes hands to the rules and draws |
| `play.py` | stand-in runner with a mouse, for trying the game without the engine |
| `make_assets.py` | draws every image in `assets/` (run it again after changing a sprite) |
| `test_core.py` | rule checks: `python test_core.py` |

## Tuning

The numbers to play with are at the top of `core.py`: `TUNING` (round length,
crates, how fast a hand must be to cut), `GOODS` (prices) and
`RECIPES` (what each order needs, and its bonus).

Two players work the same counter and one till (`--players 2`): the goods come faster.
