# Engine changes

Newest first. Each entry says what changed and why. The contract itself is in
`engine/README.md`.

## 2026-11-21: research, and three small things it asked for

`docs/engine-research.md` lists what Kinect designers and public-display studies found,
with sources, and what the engine does about each point.

- `inp.recent(name, seconds)`: a move made a moment before its instant still counts.
  Why: delay between a body and the screen is about a tenth of a second and cannot be
  removed, only forgiven.
- `inp.listen(*names)`: only the named actions fire. Why: look-alike moves cannot be
  told apart, so a game should ask only for what matters now.
- `inp.exertion`: how hard the last quarter minute was. Why: nothing in the research
  says how long a body lasts, so games get the signal and the journal will show it.

Tests: `uv run pytest engine/tests` (45 tests).

## 2026-11-21: the player in the picture, and cheaper frames

**The player's own figure** (`inp.stage`, `inp.mirror`, `inp.touch`, `inp.body`, `g.figure`):
a game can draw the player's body where it likes and test what touches which joint.
Why: until now a body was only a set of triggers (jumped, squatted). Seeing yourself
in the game and being hit, missed or brushed by things on the screen is what makes a
camera game feel like the body is really in it. The figure is eased to 60 frames a
second because the camera gives 25 to 30. `games/paraugs` draws its players this way.

**Cheaper frames** (measured with every game at 1280x720, no camera):
- The see-through figures cleared, enlarged and blended the whole screen once per person.
  Now only the box around each figure. A menu with two people in view went from 11.3 ms
  to 4.8 ms a frame.
- `G.present` enlarges the 8-bit layer straight into a surface of the window's own
  format instead of making a new see-through one each frame, and skips clearing the
  window when the picture covers it. A test checks the pixels are the same as before.
  One consequence: `g.lo` is shown opaque. Translucent things blitted onto it blend as
  before; nothing in the games drew raw alpha into it.
- Full screen on a display bigger than 1920x1080 draws at 1080p or less and lets the
  graphics card enlarge it in whole steps (`pygame.SCALED`), with `--render-scale N` to go
  lower. Why: a 4K screen is nine times the pixels of 720p and every one was filled
  by the processor. This path could not be tried on real hardware here; if it fails
  the old one is used and a line is printed.

Tests: `uv run pytest engine/tests` (44 tests).

## 2026-11-21, contract version 3: two players, and a cabinet that looks after itself

Additions only, again. A game with `players = [1]` is untouched.

**Two players** (`lock.py`, `app.py`, `contract.py`, `inputs.py`): a second `PlayerLock`
(`app.lock2`, `app.locks`), a second `PlayerInput` (`inp.players[1]`), `ctx.mode`,
`Result.scores`, a separate two-player board (`mode = "2p"` in the score file).
Why: the most fun at a cabinet is had by two people next to each other, and until now a
friend could only watch. A second person joins with the same hands-up pose once the
first is in and no round is on. Each lock is told which body the other holds, so the
two can never swap. Only games that say `players = [1, 2]` start for two; in the
others the second person counts as crowd.
- If either player is lost the round pauses; if the second leaves for good the round
  ends through `abort()`; if the first leaves for good both slots are freed.
- `games/paraugs` now plays for one or two and also uses `ctx.flow` and `inp.crowd`, so
  it is the worked example for all three.
- For the shell screens: `app.two`, `app.p2_open`, `app.can_two(spec)`, `app.player2`,
  `app.lost_lock()`, `app.player_color(slot)`. The join prompts and the two-player
  result layout are drawn by the menus thread.
- Keyboard: O brings a second puppet, I steps it onto the play area, L holds its hands
  up (join), F4 hands it the keys. `--game X --players 2` waits for two bodies.

**Demo tapes** (`engine/rbg/demo.py`): the engine tapes every round (seed plus the
player's skeleton per tick) and keeps the best one per game in `data/demos/`.
`DemoReel` plays the tapes back through the real game code.
Why: an attract screen that shows a real visitor's best round teaches the game and
invites a challenge better than a still cover. It needs no video: a game is a pure
function of seed and moves. A test now replays a taped round of every game and fails
if the score differs, which also guards that games stay deterministic.
Numbers are stored exactly; rounding to millimetres was enough to change a round.
Tapes hold no pictures, and forgetting a profile deletes its tape.

**Installation mode** (`--kiosk`, `run.py`, `App.watchdog`): full screen, no pointer,
Ctrl+Q instead of Esc, idle players let go after 75 s, error screens that close
themselves, stuck rounds ended, and a restart loop that logs a crash to
`data/crash.log` and starts the shell again.
Why: a cabinet in a pavilion has nobody to press a key when something hangs.

**Journal and statistics** (`engine/rbg/journal.py`, `engine/tools/stats.py`): one line
per event in `data/log/`, and a tool that turns them into rounds per game, round and
visit length, share of rounds left early, children, two-player rounds, crowd size and
rounds per hour.
Why: to see which games people choose and which they walk away from, and tune those.

Tests: `uv run pytest engine/tests` (42 tests).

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

Tests: `uv run pytest engine/tests` (34 tests; `test_extend.py` holds the new ones).
