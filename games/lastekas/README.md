# Lāstekas

March in Riga. Icicles grow on the eaves of an old house, the tape on the pavement
says UZMANĪBU! LĀSTEKAS!, and you are standing under them anyway.
Plug-in for the shared engine (contract version 3).

Run it: `uv run engine/run.py --game lastekas`

Your whole body is in the picture: the figure under the roof is you, like a mirror.
The game binds no moves. It only asks where your hands, head and shoulders are.

## Rules

- An icicle grows, then trembles (a red !), then falls.
- Touch a hanging one with a raised hand and it snaps off: 10 points.
- Punch a falling one out of the air: 15 points. An arm hanging at your side punches nothing.
- One on the head, an arm or the shoulders costs a hat. You have three, and you wear them.
- One that lands right next to you is a near miss: 5 points.
- Five in a row with no hit doubles the points, ten triples them.
- The caretaker on the roof shovels snow down now and then, aimed at a player. A shadow
  and red arrows show where for 1.8 s. Step out of it.
- The last 10 seconds of each winter are the thaw: everything lets go and pays double.
- Survive 60 seconds and it is spring: 50 points for every hat you still have. Then the
  next winter comes, growing faster. Only losing every hat ends the round.
- The first 9 seconds nothing grows right above a head, and a beginner is spared most
  overhead icicles after that. With one player the engine's difficulty dial sets the pace.
- People watching can bring the sun out with a cheer: 4 seconds of double points.

## Stand-in keys

| Key | Does |
| --- | --- |
| Left / Right | step sideways |
| U (hold) | both hands up |
| mouse | moves the right hand |
| O, L | a bystander walks in, cheers |

## Files

- `rules.py`: the game, plain Python, takes joints as numbers. `test_rules.py`: 15 tests.
- `game.py`: the engine adapter. Uses `inp.stage`, `inp.mirror` and `g.figure`.
- Icicles, snow and the caretaker are drawn in code. No image assets yet.

Tests: `cd games && uv run pytest lastekas`. Bots: `uv run tools/balance.py lastekas`.

Two players stand side by side under the same roof, each with their own hats and score (`--players 2`). One who runs out of hats is out and the other plays on.
