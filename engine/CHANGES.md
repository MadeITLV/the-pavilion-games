# Engine changes

Newest first. Each entry says what changed and why. The contract itself is in
`engine/README.md`.

## 2026-11-21, contract version 2: more to do with a body, and with the people around it

Everything here is an addition. No version 1 game needs a change.

**Eight new moves** (`engine/rbg/moves.py`): `run`, `clap`, `one_leg`, `reach`, `step`,
`still`, `energy`, `steer`.
Why: the six games used 13 moves, mostly squat, jump and hand swings. Camera games are
the most fun when the whole body is asked for something new every round: running on
the spot (a chase), freezing like a statue, standing on one leg, clapping, steering a
tram with both hands. Each one works on the keyboard puppet too (T, C, Z, H/Y, W/S,
comma and full stop), so it can be built and tested without a camera.
- `run` counts steps only from the second alternating one, so a single kick or a
  jump is never a run.
- `still` is quick to notice a movement and slow to forgive it, which is what a
  statues game needs.
- A `spin` move was tried and dropped: the camera source corrects swapped left and
  right sides, so a turned back cannot be seen in the skeleton.

**The crowd** (`engine/rbg/crowd.py`, read as `inp.crowd`): how many people are watching,
whether they cheer (both hands up), how lively they are, who jumped.
Why: at an installation there are always more people watching than playing. Letting
them cheer the player on makes the wait part of the game and costs the player nothing.
Keyboard: O brings a bystander in, L makes them cheer, J makes them jump.

**Difficulty that follows the player** (`engine/rbg/flow.py`, read as `ctx.flow`): a dial
0 to 1 that a game feeds with `hit()` and `miss()` and reads with `pick(easy, hard)`.
Why: the same game has to be fair to a six-year-old and still busy for a regular. The
dial settles where the player succeeds about three times in four. A child (under
about 1.40 m, measured at joining) starts gentler; a named player starts a little
under where they ended last time (new `skill` table in the score file).
`ctx.players[0].height` and `.child` are there for games that want them directly.

**Tools** (`engine/tools/`, `engine/rbg/headless.py`):
- `bot.py` plays every game with random puppet moves and no window. Why: to find
  crashes, rounds that never end and slow frames before a person does. It is also a
  test now, so every merge plays every game.
- `session.py info | moves | peaks | play` reads a `--record` file. Why: thresholds
  were guesses; `peaks` shows how high, deep and fast a real body moved and how many
  of those moves clear each threshold.
- Recordings now carry marks (registered, round with seed, result), so a long
  session can be cut into rounds.

**A fix**: a move made during a hit-stop (the short freeze from `ctx.fx`) was lost,
because the input was ticked while the game was not. The camera frames of a freeze
are now held and fed on the first tick after it.

Tests: `uv run pytest engine/tests` (33 tests; `test_extend.py` holds the new ones).
