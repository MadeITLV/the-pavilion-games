# Engine changes

Newest first. Each entry says what changed and why. The contract itself is in
`engine/README.md`.

## 2026-11-21: a polish pass on the shell and the shared effects

The flow around a round, readability from 3 m and frame cost. No rules, no move
detection and no signatures changed; every new argument is optional.

- **Game over is no longer a hard cut.** The round's last frame stays up for 0.8 s,
  dimming under a big "SPĒLES BEIGAS", then the best moment (or the result) fades up
  from dark; the replay fades into the result the same way. Enter skips it. A round
  that ends early (a player left) still goes straight on. `App.opening` is true for
  the whole opening of the result screen; `App.replaying` still means the replay only.
- **A round fades up** from dark (0.3 s, the lo layer only) instead of cutting in,
  unless the game set a flash of its own in `start`.
- **Pause and resume are heard and read.** A low beep when the player is lost, a tick
  each second of the countdown, a "go" and a green "AIZIET!" when they are back.
  "ATGRIEZIES LAUKUMĀ" is twice as big, and the pause words are outlined.
- **Pops and banners read over photos**: every `fx.pop`/`fx.banner` is drawn with a
  one-dot dark outline (was a drop shadow), and fades by alpha. A new banner replaces
  one still showing at the same height instead of printing over it. `g.text` takes
  `outline=` and `alpha=` for games that want the same.
- **Shell text**: "JAUNS REKORDS!" is big and steady in amber (was a small carmine
  blink with a light shadow); the replay's "ATKĀRTOJUMS" heading matches the other
  screen titles; "MEKLĒJU SPĒLĒTĀJU..." is twice as big; the player's name moved to
  the top right, where the BEIGT tile no longer covers it.
- **Music after a pause**: a round left while paused (the player walked off) kept the
  music at 30% for every screen after it. Fixed (`Sound.music_volume(v, now=False)`).
- `ROUND_MAX` (the --kiosk "stuck round" watchdog) is 30 minutes, not 15: rounds end
  only when the player fails now.

Frame cost:

- `fx.draw` faded pops by mixing their colour, so a fading word was a new font picture
  every frame. One picture per word and size now; the fx stress test at full size
  went from 1.10 to 0.81 ms a frame, worst 4.0 to 2.2 ms.
- The font cache emptied itself completely at 600 pictures, so every line on the
  screen was drawn anew in one frame (a hitch). It now drops the oldest one.
- `G.present` scales the 8-bit layer straight into the window instead of into a
  surface that was then copied: about 2.1 to 1.4 ms a frame at 1280x720.
- The coach box and the attract reel scale into one kept surface, not a new one a frame.
- `Moments` weighs frames as they come and keeps only those around the best of each
  kind (and the last second). A round used to keep every frame and go through all of
  them on the frame it ended: 61 ms after a 3-minute round, about 0.3 s after 15
  minutes, growing without end. Now about 8 µs per camera frame during play, a few
  hundred frames kept, and nothing left to do at the end.

## 2026-11-21: a clap that is easier to make

R: the clap needs more sensitivity. Three things made real claps miss on a webcam: the
wrists had to come within 0.45 shoulder widths (in a clap they stay a hand apart, and a
slow camera rarely catches the closest frame), the hands had to open past 0.95 shoulder
widths before the next clap (quick claps open far less), and the closing speed asked
for was high. Now: `near` 0.62, `min_speed` 0.9, and the next clap is ready once the
hands have parted by `open` (0.22) from where they met. To keep it honest the hands
must be closing two frames running (one misplaced wrist is not a clap) and a clap is
never read on the way out. On the stand-in pictures: missed claps went from 3.3% to 0
(normal), 20% to about 5% (bad) and 1.1% to 0 (room), with no extra claps. The level
(`touch`, `far`) reads as before. Not yet tried on a real recording with claps in it.

## 2026-11-21: nothing needs the feet, and a jump that reads sooner

R: the room is too small, so the feet are often out of the picture; knees are the lowest
point to count on. And: the jump can be more sensitive.

- Joining, the lock and the whole-body check no longer need ankles: `rbg.lock.with_feet`
  puts a missing ankle straight below its knee (confidence 0), and `rbg.lock.whole(body)`
  is `with_feet(with_hands(body))`. The baseline keeps `knee_y`, and
  `frame.knee_lift(side)` says how far a knee is above where it stood.
- `kick`, `run`, `one_leg` and the replayed best moment read knees instead of ankles.
  `hands_low` means hands at the knees or lower. `jump`, `squat`, `stand`, `step`, `lane`
  were hips only already.
- `kick` cannot be told from one sharp knee lift any more, so it waits until the other
  knee has been down for 0.45 s: a run fires at most one kick, on its first step.
- `run` also counts steps from the hips bobbing, for runners who barely lift their knees.
- `jump` now fires at take-off, from how fast the hips go up (`min_speed`), not from a
  height reached. On R's webcam recording (feet out of view, 11 real jumps in a tram
  round): all 11 are caught about 0.2 s before the top, and none fire while running or
  standing up from a squat. Real jumps there rise at 2.5 leg lengths a second or more,
  running bobs at 1.0 or less; standing up fast is as quick as a jump but rises little,
  which is what `from_squat` is for. The old rule fired on running bobs.
  `pedejais-tramvajs` had its own `min_rise = 0.10`; removed so it takes the new default.
- `--noise room` and `movecheck --profile room`: a webcam picture with no ankles. Every
  move passes on it (jump 0% missed, kick 9.5%, run 3%).
- Open: `step` fires now and then on a webcam while standing (the distance guess
  wobbles); a deadband on the shoulder correction cured that but let a forward bend read
  as a step back, so it is left as it was.

## 2026-11-21: one player only

R: single-player games only. A second person can no longer join: `App.p2_open` is False
unless the program is started with `--two-players` (or `--game X --players 2`), so the
second lock never starts and nothing prompts or waits for anyone. A second body is a
bystander like any other and still counts for the crowd's cheer. The two-player code
stays, dormant, and costs nothing while off.

## 2026-11-21: the round's best moment, replayed

The result screen now opens with about three seconds of the player's own figure at
half speed, with a trail, at the best moment of the round: the highest jump ("LĒCIENS
34 CM"), the fastest hand ("ĀTRĀ ROKA 38 KM/H"), the highest kick, the deepest squat,
or a moment the game pointed at with the new `ctx.moment(label, strength, player)`.

Why: the research notes say the pull of a camera game is seeing yourself in it, and the
best part of a round is over in a blink and never seen by the player, who was busy.
A number in real units is something to beat and to show a friend, in any game, without
the game doing anything. Bystanders get a second look at what just happened.

How: `rbg.moments` keeps the round's body frames (numbers only), picks at the end, and
the shell draws it (`App.draw_moment`, the first phase of the result state, so nothing
that waits for the result screen had to change). Measured through the noisy stand-in:
a player who stands or fidgets gets no replay, jumps read 31 to 34 cm against a true
34, on every profile. Centimetres and km/h use the real-size factor on a webcam.
`--no-replay` turns it off; Enter skips it; a round ended early has none. The journal
gets a `moment` line with the kind, so we can see which moments people make.

Tests: `uv run pytest engine/tests` (62 tests).

## 2026-11-21: full screen by default, on the biggest display

`run.py` starts in full screen unless `--window`/`--windowed` is given (headless runs
with `SDL_VIDEODRIVER=dummy` stay windowed). `--display N` picks the display; by default
`render.pick_display` takes the biggest, so an external monitor wins. `pick_render_scale`
now returns `(scale, gpu)` and caps the drawing at scale 4 (1280x720, the sprites' own
density); bigger displays get `FULLSCREEN | SCALED` and the graphics card fills the screen.

## 2026-11-21: joining with the hands out of the picture, and a pointer that leads

- **Joining.** A tall player near a webcam raises the hands out of the top of the
  picture. A body without wrists was not a whole body, so it could not join and was told
  to show its feet. A missing wrist is now placed beyond the elbow where a straight arm
  would have it (`lock.with_hands`), so the join pose is seen and the arm still gets
  measured. Measured through the noisy stand-in, joining works 24 times of 24 on every
  profile, in 1.7 s usually and 3.5 s at worst on the bad one, and in whole bot rounds of
  all eleven games the player was never lost.
- **Hand pointers lead.** A moving pointer is drawn up to 0.07 s ahead of the last
  camera frame, from its steadied speed, never more than 24 units, and not at all below
  40 units a second. Why: the pointer ran 118 to 139 ms behind the hand on a good to
  usual picture; with the lead it is 83 to 110 ms, and no shakier at rest. Set
  `rbg.inputs.POINTER_LEAD = 0` to switch it off.

Tests: `uv run pytest engine/tests` (59 tests).

## 2026-11-21: a webcam's guesses about size and distance, put right

A webcam has no depth, so the camera source takes every torso to be half a metre long
and scales the body to fit. Two things followed from that, both now handled in the engine
(the camera source itself is untouched):

- **A child measured as tall as an adult**, so `player.child` was never true on a webcam
  and children got the adult starting difficulty. A head barely grows after the age of
  five (ear to ear is about 14.5 cm on anyone), so the lock now reads the real height
  from the width of the head against the body while the player joins: `lock.height`,
  passed on as `player.height`. With depth nothing changes. The figures are from body
  measurement tables, not yet from a real child in front of the camera.
- **A child had to stand much nearer than an adult to be let in**: the camera put a
  child at 3 m out at 4 m, past the far edge of the play area, while under 2 m the feet
  leave the picture. `lock.place(body)` gives a body's spot in real metres, by the same
  head measure; the play area and the "come closer" hints use it.
- **Bending forward read as stepping back** (the torso looks shorter), so `step` fired
  on a squat. `PlayerFrame.distance` now divides the guess by how much wider than at
  joining the shoulders seem, since a body that only bent did not grow. `offset_z` and
  the `step` move use it. `PlayerFrame.flat` says whether a frame has depth at all.

Tests: `uv run pytest engine/tests` (57 tests).

## 2026-11-21: moves measured against a rough camera, and every move without depth

Until now detectors were only ever run against the keyboard puppet, which is perfect.
`rbg.sources.noisy` spoils any source the way a pose model does (frame rate, dropped
frames, jitter, a wrist that jumps for one frame or goes missing, delay; profile
`webcam` also has no depth) and `engine/tools/movecheck.py` counts what each move then
loses or invents. `uv run engine/run.py --noise webcam` plays through the same picture.

What the first measurement showed, and what was changed for it (usual picture, 30 a second):

| move | before | after | change |
| --- | --- | --- | --- |
| swing | 21 false fires a minute standing still | 0 | fires only when the frame before moved the same way; a misplaced wrist jumps out and back |
| wave | 33% lost, 12 extra a minute | 0% lost, 0 extra | turns counted by distance travelled back, not by speed; stays on while the waving goes on |
| steer | 52 switch-ons a minute while fidgeting | 0.2 | hands must be clearly above the hips (hanging arms end at hip height) |
| still | flickered 12 times a minute standing still | 0.7 | each joint is the middle of its last three places, speed over 0.15 s |
| run | 10% of steps lost | 3% | the lifted foot is compared with the other foot, not with a fixed height |
| arms out | dropped out 1 to 4 times a minute | under 1 | holds more loosely once held |
| kick | 1.3 false fires a minute on a webcam | 0 | same two-frame rule as swing |

With no depth (R: the webcam is the main input):

- `lunge` lost every fire, because it read only the hand's distance. It now also reads
  the arm getting shorter in the picture (both halves of the arm, so a hand at the face
  is not a thrust). 1.6% lost on the webcam profile. The event's `x, y` is now where the
  hand aimed when the thrust began, because a hand thrust at the camera drifts toward
  the shoulder in the picture. The keyboard puppet's arm now does the same.
  The games thread added a second webcam grab at the same time (a hand brought down
  fast that stops); both are in, and one grab rests the hand for a moment so the arm
  coming back is not counted as another.
- `kick` lost 27%: a kick at the camera shows only its rise. It asks for 0.6 of
  `min_speed` when there is no depth. 5% lost now.
- The lock dropped the player whenever a wrist or ankle was missing for a quarter of a
  second (21 times in the rough runs). It now keeps the player and fills the joint from
  its last place, confidence 0. Why: hands leave the picture and hide behind bodies all
  the time, and a game should not pause for that.

Still true after tuning, and not fixable in a detector: **frame rate matters far more
than jitter.** Lost fires by camera frames a second (flap / kick / lunge / clap): 30: 0 /
1 / 0 / 2 percent; 20: 5 / 10 / 5 / 6; 15: 13 / 14 / 8 / 10; 10: 21 / 12 / 29 / 16.
Tripling the jitter at 30 a second costs almost nothing. So for quick moves a smaller
pose model at 25 to 30 a second beats a steadier one at 15. Slow poses (squat, lean,
hands up, lane, reach, step) lose nothing even at 15.

Delay: a fire arrives 110 to 190 ms after the clean reading on the usual picture (90 ms
of that is the camera), wave and flap near 300 ms. Games should keep using
`inp.recent()` for anything timed.

**Frame meter.** F1 now shows screen and camera frames a second and the engine's own
milliseconds a frame; the journal gets a `perf` line once a minute. Why: R saw the
webcam's frame rate fall. Measured here the engine costs 3 to 5 ms of the 16.7 ms a
frame has (attract, menu and three games at 1280x720), less than before the drawing
work of the last round, so the engine is not what slows the camera; the meter shows
which side is slow on the real machine.

Tests: `uv run pytest engine/tests` (55 tests).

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

Tests: `uv run pytest engine/tests` (46 tests).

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
