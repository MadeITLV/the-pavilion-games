# Retro-body engine: plug-in contract

This folder is the shared engine for all six games. It is owned by the thread
"Build shared game engine". Game threads build against this file and do not edit
anything under `engine/`. If you need something the contract lacks, message that
thread.

Contract version: **3** (2026-11-21). Versions 2 and 3 only add things (new moves,
`ctx.flow`, `inp.crowd`, two players, the tools); every version 1 game runs unchanged. What changed and why is
logged in `engine/CHANGES.md`.

## 1. Language and libraries

- Python 3.11 or newer, drawing with **pygame** (`uv sync` installs pygame-ce; plain `pygame` 2.x also works).
- Config files are **TOML** (read with the standard library `tomllib`), not YAML.
- A game imports only `rbg` (the engine package), `pygame` and the standard library.
- Keep your rules in a pure module if you like. Only `game.py` needs to know the engine.

## 2. Folder layout

```
/mnt/project-files/
  engine/                 the engine (do not edit)
    README.md             this file
    run.py                launcher
    rbg/                  engine package
  covers/                 existing cover images
  games/
    paraugs/              tiny example game, copy it
    tirgus-cirtiens/
    pedejais-tramvajs/
    jumta-balodis/
    kanala-piles/
    uz-kortockam/
    baravika/
      game.toml           manifest
      controls.toml       action names bound to moves
      strings.toml        every on-screen string, Latvian
      game.py             the Game subclass
      assets/             PNG sprites, backdrops, sounds (wav or ogg)
      ...                 any other modules of yours
```

Folder names are exactly the ones above (lower case, hyphens, no diacritics).
The folder is loaded as a Python package, so inside it use **relative imports**:
`from .core import Rules`, never `import core`.

## 3. Manifest: `game.toml`

```toml
id = "tirgus-cirtiens"          # same as the folder name
title = "Tirgus cirtiens"       # Latvian, shown in the menu
cover = "../../covers/tirgus-cirtiens.png"   # path relative to the game folder
players = [1]                   # [1], or [1, 2] for a game that two can play at once
rules = 1                       # raise when scoring changes; old boards are archived
on_lost = "pause"               # "pause" (default) or "continue"
practice = ["CIRTIENS", "SPERIENS"]   # actions the player tries once before a round; [] to skip
hidden = false                  # true keeps the game out of the menu

[score]
format = "Ls {whole},{cents:02d}"   # fields: n, whole (n // 100), cents (n % 100)
```

`format` defaults to `"{n}"`. For anything fancier define `format_score(self, n) -> str`
on your Game class and it wins.

## 4. Controls: `controls.toml`

One table per action. `move` picks a detector from the engine's move library,
the other keys are that detector's parameters (all optional).

```toml
[actions.LEC]
move = "jump"

[actions.TUPIES]
move = "squat"
on = 0.45          # level at which the action counts as "on"

[actions.TUPIES_TURI]
move = "squat"
on = 0.45
hold = 0.6         # also fire once after being on for 0.6 s
```

Action names are yours: upper case ASCII letters, digits and underscore.

Every action, whatever its move, gives the game the same five things:

| Read with | Meaning |
| --- | --- |
| `inp.level(NAME)` | 0.0 to 1.0, how strongly the move is being done right now |
| `inp.value(NAME)` | signed or stepped reading where a move has one (lane, lean), else same as level |
| `inp.held(NAME)` | seconds the action has been continuously on (level >= `on`), 0.0 when off |
| `inp.down(NAME)` / `inp.up(NAME)` | True on the tick it turned on / off |
| `inp.fired(NAME)` | the Event if the move fired this tick, else None |

### Move library

Distances are fractions of the player's own body, so one file fits a child and an adult.
Defaults are starting values to be tuned on the real camera.

| move | level | value | fires | parameters (default) |
| --- | --- | --- | --- | --- |
| `squat` | depth, 0 standing to 1 full squat | same | on `hold` only | `on` (0.45), `hold` (none), `full` (0.40 of leg length = level 1) |
| `jump` | height of the current jump | same | once per jump, at take-off, `strength` = height | `min_speed` (1.15 leg lengths a second: how fast the hips must go up), `from_squat` (0.15 of leg length: the rise asked for when the player was squatting a moment ago, so standing up is not a jump), `min_rise` (0: extra rise asked for on top). Read from hips and knees only; running on the spot does not fire it |
| `stand` | 1 while standing upright | same | when the hips return to standing after a squat | `on` (0.5) |
| `lane` | 1 when off centre | -1 left, 0 middle, 1 right | on every lane change, `side` set | `step` (0.22 of body height sideways per lane) |
| `lean` | amount of lean, 0 to 1 | signed, -1 left to 1 right | no | `on` (0.5), `full` (25 degrees = 1) |
| `flap` | 0 | 0 | once per downstroke of both arms, `strength` 0 to 1 | `min_speed` (2.0 arm lengths per second) |
| `arms_out` | 1 when both arms are held out flat and still | same | no | `on` (0.6) |
| `swing` | current speed of the fastest hand, 0 to 1 | same | once when a hand passes `min_speed`: `side`, `strength`, and the path so far `x0,y0` to `x,y`. To cut along the rest of the swing, follow `inp.pointer(side)` while its `.speed` stays high | `min_speed` (3.0 arm lengths per second) |
| `kick` | 0 | 0 | once per kick, `side`, `strength`. Read from the knee (feet are never needed), so a sharp knee lift is a kick too; the first step of a run can pass for one, later steps cannot | `min_speed` (2.5 leg lengths per second), `flat_speed` (0.6: the share of `min_speed` asked for when the camera has no depth, where a kick at the camera shows only its rise) |
| `lunge` | reach of the furthest hand toward the camera | same | once per grab, `side`, `strength`, `x,y`. A grab is a hand thrust toward the camera (with depth the wrist's distance is read, on a webcam the arm is seen getting shorter; `x,y` is where the hand aimed when the thrust began) or a hand brought down fast that then stops (`x,y` where it landed) | `min_reach` (0.55 arm length), `min_speed` (1.5), `flat_rise` (0.3), `down_speed` (2.0 arm lengths per second), `down_drop` (0.25 arm length) |
| `hand_to_mouth` | closeness of the nearer hand to the mouth | same | once each time a hand arrives, `side` | `on` (0.7) |
| `wave` | 1 while a hand is waving | same | once per wave started, `side` | `on` (0.5), `min_swing` (0.12 arm lengths the hand must come back to count a turn), `turns` (2), `window` (0.9 s) |
| `hands_up` | 1 when both wrists are above the head | same | no | `on` (0.6) |
| `hands_low` | 1 when both wrists are down at the knees or lower | same | no | `on` (0.6) |
| `run` | pace of running on the spot, 1 at `full` steps a second | same | once per step from the second step on, `side`, `strength` = pace. Steps are read from the knees coming up in turn, or from the hips bobbing when the knees barely lift | `min_lift` (0.08 of leg length), `bob` (0.02 of leg length: the hip bob that counts as a step), `full` (4.0 steps a second), `gap` (0.8 s between steps ends the run) |
| `clap` | closeness of the two hands | same | once per clap, `strength` = how hard, `x,y` where | `near` (0.62 shoulder widths between the wrists: a camera sees wrists, not palms), `min_speed` (0.9 shoulder widths a second, closing), `open` (0.22: how far the hands must part before the next clap), `far` (0.95) and `touch` (0.45) set the level |
| `one_leg` | 1 while one knee is raised and the other is not | -1 left knee up, 1 right knee up | on `hold` only | `min_lift` (0.12 of leg length) |
| `reach` | how high the higher hand is above the head | -1 left hand, 1 right hand | once each time a hand gets up there, `side`, `x,y` | `full` (0.45 arm length above the nose = level 1) |
| `step` | 1 when off the home spot | 1 a step toward the camera, 0 home, -1 a step back | on every change | `step` (0.18 of body height). Steadier with a depth camera; a webcam guesses distance from body size |
| `still` | 1 while the whole body holds still | same | on `hold` only | `quiet` (0.10 body heights a second), `limit` (0.45), `over` (0.15 s over which speed is taken) |
| `energy` | how much the hands and feet are moving, averaged over about a second | same | no | `full` (0.5 body heights a second = level 1), `smooth` (0.7 s) |
| `steer` | how far the wheel is turned, 0 with the hands down | -1 hard left to 1 hard right; hold both hands up like a wheel, right hand down turns right | no | `full` (40 degrees = 1), `min_width` (0.6 shoulder widths between the hands), `min_up` (0.25 of the torso: how far above the hips the hands must be) |

`down` and `up` work for every move (they are derived from level against `on`).
`hold = seconds` works for every move and adds one fire per continuous hold.
Left and right are the **player's own** left and right. The picture is mirrored,
so the player's right hand appears on the right of the screen.

Hand pointers need no binding, see `inp.pointer()` below.

A game may add its own detector: put `moves.py` in the game folder with a class
that subclasses `rbg.Move`, and name it in controls as `move = "local:ClassName"`.

## 5. The game class: `game.py`

```python
from rbg import Game, Result

class TirgusCirtiens(Game):            # any name; the engine finds the Game subclass
    def start(self, ctx):
        self.ctx = ctx
        self.score = 0
        self.time_left = 60.0

    def update(self, dt, inp):
        self.time_left -= dt
        cut = inp.fired("CIRTIENS")
        if cut:
            self.score += 5
            self.ctx.sound("hit")
        if self.time_left <= 0:
            return Result(self.score, detail={"cut": 3})
        return None

    def draw(self, g):
        g.lo.fill(g.pal.daugava)
        g.text(self.ctx.t("hud.score"), 4, 4, g.pal.plaster)
        g.sprite(self.ctx.image("herring.png"), 160, 90)
```

The engine calls `start` once per round, then `update` and `draw` 60 times a second.
While the engine is paused (player lost) `update` is not called; `draw` still is, and
the engine draws the pause over it.

Optional: `abort(self)` is called if the player leaves for good in the middle of a
round. Return a `Result` to save the score so far, or None (the default) to drop the round.

### `ctx` (given to `start`, keep it)

| Member | What it is |
| --- | --- |
| `ctx.players` | list of players; each has `.name`, `.slot`, `.best` (personal best or None), `.guest` |
| `ctx.record` | top score on this game's board, or None |
| `ctx.rng`, `ctx.seed` | a seeded `random.Random` and its seed; use it for all randomness |
| `ctx.t(key, **fields)` | string from `strings.toml`, formatted with `str.format` |
| `ctx.image(name)` | `pygame.Surface` loaded from `assets/name`, cached, with alpha |
| `ctx.sound(name, volume=1.0, pitch=None)` | plays `assets/name.wav` or `.ogg`, or a built-in: `blip`, `hit`, `miss`, `coin`, `jump`, `lose`, `fanfare`, `pop`, `tick`, `whoosh`, `swish`, `thud`, `chop`, `splash`, `crunch`, `chime`, `step`, `hurt`, `power`, `count`, `go`, `quack`, `boing`, `bell`, `tink`, `meow`, `coo`, `shutter`, `chatter`, `giggle`, `honk`, `chirp`, `cuckoo`, `woodpecker`, `gull`, `plip`, `drip`, `dog`, `static`, `cheer`, `clap`. Built-ins shift a semitone at random so repeats don't grate; `pitch` (semitones) fixes it |
| `ctx.combo_sound(n)` | a note that climbs a pentatonic scale with the nth hit of a chain |
| `ctx.music(mood=None, hurry=False)` | the round's loop starts by itself; call this to switch mood or, with `hurry=True`, speed it up for the last seconds. `ctx.music_stop()` stops it |
| `ctx.fx` | the round's effects, see "Game feel" below |
| `ctx.moment(label=None, strength=1.0, player=0)` | marks now as worth replaying after the round, see "The best moment" below |
| `ctx.format_score(n)` | the score as the board prints it |
| `ctx.W`, `ctx.H` | 320, 180 |
| `ctx.pal` | the shared palette |
| `ctx.manifest` | your `game.toml` as a dict |
| `ctx.flow` | the difficulty dial that follows this player, see "Difficulty that follows the player" below |

Each player in `ctx.players` also has `.height` (metres, measured when they joined, or None)
and `.child` (True under about 1.40 m).

### `inp` (given to `update`)

`inp` is player one's input. In a two-player round `inp.players[1]` is player two
and has the same methods.

- `inp.level(name)`, `inp.value(name)`, `inp.held(name)`, `inp.down(name)`, `inp.up(name)`, `inp.fired(name)` as in the table above.
- `inp.recent(name, seconds=0.2)`: the Event if the move fired within the last `seconds`, else None; each fire is handed out once (`take=False` to peek). Use it wherever timing matters: a jump a moment before the obstacle should count, because a body is slower than a button and the camera adds delay.
- `inp.listen("LEC", "TUPIES")`: from now on only these actions fire and turn on or off; the others stay quiet though their levels are still read. `inp.listen()` hears everything again. Asking only for the move that matters now stops one move setting off another.
- `inp.exertion`: 0 to 1, how hard the player has moved over the last quarter minute. Ease off after a hard stretch.
- `inp.events`: every Event this tick, in order.
- `inp.pointer("right")`, `inp.pointer("left")`: a Pointer with `.x`, `.y` (floats in 320x180 screen units, can leave the screen), `.tracked` (bool), `.speed` (arm lengths per second, updated every tick), `.vx`, `.vy` (screen units per second). `inp.pointer()` gives the more active hand. A moving pointer is drawn up to 0.07 s ahead of where the camera last saw the hand (at most 24 units), which takes back about a third of the camera's delay; a resting one sits exactly on the hand.
- `inp.frame`: the raw player frame (3D joints, baseline, signals) for custom detectors, or None.
- `inp.t`: seconds since the round started, pauses excluded.
- `inp.crowd`: the people watching, see "The crowd" below.
- `inp.stage(...)`, `inp.mirror()`, `inp.touch(x, y, r)`, `inp.body`: the player's own figure in the picture, see "The player in the picture" below.

An **Event** has `.action`, `.kind` ("fire"; down and up are read with `inp.down/up`),
`.strength` (0 to 1), `.side` ("left", "right" or None), `.x`, `.y` (screen units where it
makes sense, else None), `.x0`, `.y0` (start of a swing's path, else None), `.t`.

### Ending a round

Return `Result(score, detail={}, title=None)` from `update`. `score` is one whole
number where higher is better. `detail` is a small dict of plain values, saved with
the score. `title` is an optional rank shown on the result screen. The engine then
saves the score and shows the result screen. Do not draw your own high-score table.

### `g` (given to `draw`)

Two layers. Draw the 8-bit world on `g.lo` and the detailed sprites with `g.sprite`.

| Member | What it is |
| --- | --- |
| `g.lo` | `pygame.Surface`, 320x180, shown opaque. Use any pygame drawing on it. Scaled up in whole steps with hard pixels |
| `g.hd` | `pygame.Surface` with alpha, `320*g.scale` by `180*g.scale`, cleared every frame, drawn above `g.lo` |
| `g.scale` | whole number, screen pixels per lo unit (4 on a 1280x720 window) |
| `g.sprite(img, x, y, h=None, anchor="center", flip=False, angle=0, alpha=255)` | draws a high-definition sprite on the hd layer at lo position (x, y). `h` is its height in lo units; default is image height / 4, so author sprites **4 pixels per lo unit** (a 1280x720 sheet covers the screen). `anchor`: "center", "midbottom", "midtop", "topleft". Draws at once, so call order is draw order on `g.hd`. Scaling is cached and keeps hard pixels (no smoothing) |
| `g.text(s, x, y, color, scale=1, align="left", shadow=None, layer="lo", plate=None, outline=None, alpha=255)` | shared pixel font. `plate` fills a colour behind the line so a HUD stays readable over a busy backdrop; `outline` (usually `g.pal.balsam`) rings every letter with a one-dot dark edge instead, which reads over a photo without hiding it. `alpha` below 255 fades the text. Glyph cell 6x12 lo units at scale 1 (5x7 letter, marks above and below). `align`: "left", "center", "right". Returns the width |
| `g.text_width(s, scale=1)` | width without drawing |
| `g.pal` | the palette |
| `g.shake(dx, dy)` | offsets both layers for this frame |
| `g.nudge(dx, dy)` | adds to this frame's offset (what `ctx.fx` uses) |

### The player in the picture

A game can put the player's own body on the screen and let things touch it: dodge with
the whole body, head a ball, catch with a foot. Say once where the figure stands, then
read its joints as screen points and draw it.

```python
def update(self, dt, inp):
    self.inp = inp
    inp.stage(cx=160, floor_y=165, height=90)       # feet at (160, 165), 90 units tall
    part = inp.touch(self.ball.x, self.ball.y, r=8)  # "nose", "l_wrist", "r_ankle"... or None
    if part == "nose":
        ...                                         # headed it
    pts = inp.mirror()                              # {joint: (x, y)}, {} while not seen

def draw(self, g):
    g.figure(self.inp)                              # the same figure, where touch() tests it
```

- It is a mirror: the player's right hand is on the right, a jump leaves the floor, a
  squat gets shorter. `follow=True` (the default) moves the figure sideways with the
  player's own steps; `follow=False` pins it at `cx`.
- The figure is eased to 60 frames a second, so it glides between camera frames.
- `g.figure(inp, style="dressed")` draws the player as a chunky 8-bit person in a
  tracksuit (jacket in the player's colour) and knitted cap instead of a flat shape.
- `inp.touch(x, y, r, parts=("l_wrist", "r_wrist"))` tests only some joints. Joint names:
  nose, l_/r_ shoulder, elbow, wrist, hip, knee, ankle.
- `g.figure(inp, color=None, alpha=255, outline=None, hands=None, shadow=True)` draws on
  the hd layer. The colour defaults to the player's own (amber, light blue for player two).
- Each player has their own stage: `inp.players[1].stage(cx=210, ...)`.

### Two players

Put `players = [1, 2]` in `game.toml` and the game may be started for two. A second
person joins like the first, with both hands up, any time the first is in and no round
is on. If two are registered when your game starts, the round is for two; otherwise
it is the one-player round it always was. A game with `players = [1]` is never
started for two (the second person then counts as crowd and can cheer).

```python
def start(self, ctx):
    self.n = len(ctx.players)          # 1 or 2; ctx.mode is "1p" or "2p"
    self.scores = [0] * self.n

def update(self, dt, inp):
    for i, p in enumerate(inp.players):          # the same code for one or two
        if p.fired("LEC"):
            self.scores[i] += 10
    ...
    return Result(sum(self.scores), scores=self.scores)
```

- `inp` is still player one; `inp.players[1]` is player two, with every method `inp` has
  (their own actions, pointers, `frame`). `p.slot` is 0 or 1, `p.present` is True while
  that player's body is in view.
- `ctx.players[1]` is the second player (`.name`, `.best`, `.height`, `.child`, and
  `.flow`, their own dial if you want a handicap; `ctx.flow` is one dial for the round).
- `Result.score` is the pair's score and goes on a separate two-player board. Give
  `scores=[first, second]` as well and the result screen can name a winner.
- Draw player one in amber and player two in light blue (`g.pal.lite(g.pal.tram)`), the
  colours of their see-through figures.
- If either player is lost the round pauses. If player two leaves for good, `abort()` is
  called and its Result (if any) ends the round.
- The two bodies stand side by side, each with their own standing spot: `lane`, `step`
  and the hand pointers are measured from where each one registered.
- Try it: `uv run engine/run.py --game paraugs --players 2`, then O and I to bring the
  second puppet in. `games/paraugs` is the worked example.

### Difficulty that follows the player: `ctx.flow`

A dial from 0 (as gentle as your game gets) to 1 (as hard as it gets). Tell it what
happens and read the level when you decide how fast, how many or how far.

```python
def update(self, dt, inp):
    flow = self.ctx.flow
    if caught:
        flow.hit()                    # the player managed something
    if dropped:
        flow.miss()                   # the player failed at something
    self.gap = flow.pick(2.0, 0.7)    # seconds between ducks: 2.0 at level 0, 0.7 at level 1
    self.kinds = flow.step(1, 2, 3)   # or one of a few settings
```

- The dial settles where the player succeeds about three times in four (`flow.target`),
  moving fast in the first few calls and gently after.
- It starts at 0.30 for a guest, 0.15 for a child, and for a named player a little under
  where their last round of this game ended. The engine saves that; you do nothing.
- `flow.hit(weight)` and `flow.miss(weight)` take a weight for big and small things.
  Also there: `flow.level`, `flow.start`, `flow.peak`, `flow.streak` (negative for a run
  of failures), `flow.hits`, `flow.misses`, `flow.accuracy`.
- A game that never calls `hit` or `miss` is untouched. Keep the score honest: if the
  dial makes things easier, let harder things pay more (multiply by `1 + flow.level`).

### The crowd: `inp.crowd`

Everyone the camera sees who is not playing. They never registered, so they cost the
player nothing, and a game can let them help: cheer to slow the clock, jump to shake
the tree. With nobody watching every number is 0, so no check is needed.

| Member | What it is |
| --- | --- |
| `inp.crowd.count` | how many people are watching (in view for half a second or more) |
| `inp.crowd.cheer` | 0 to 1, the share of them holding both hands up |
| `inp.crowd.cheered` | True on the tick the crowd starts cheering |
| `inp.crowd.energy` | 0 to 1, how lively they are |
| `inp.crowd.jumps` | how many of them jumped this tick |
| `inp.crowd.people` | the bystanders, left to right; each has `.x` (0 to 320, where they stand on the screen), `.z` (metres from the camera), `.hands_up`, `.cheer`, `.energy`, `.jumped`, `.id` |

### The best moment, once more: `ctx.moment()`

After a round the result screen opens with a slow replay of the player's own figure at
the round's best moment, with a trail and what was measured: `LĒCIENS 34 CM`,
`ĀTRĀ ROKA 38 KM/H`. The engine finds the highest jump, the fastest hand, the highest
kick and the deepest squat by itself. A game can point at a moment of its own:

```python
ctx.moment(ctx.t("golden_duck"), strength=1.0)      # right now; a few words for the caption
ctx.moment(player=1)                                # in a two-player round: whose moment
```

What the game points at wins over what the engine finds. It changes nothing in the
round, keeps only skeleton numbers, and lasts about three seconds (Enter skips it,
`--no-replay` turns it off). A round ended early has none.

### Game feel: `ctx.fx`

The engine ticks `ctx.fx` before `update` and draws it after `draw`, above
everything. Coordinates are lo units; pieces snap to the lo grid so they
look 8-bit. It has its own random stream, so effects never change a seeded round.

| Call | Does |
| --- | --- |
| `fx.good(x, y, text=None, color=None)` | a clean hit: sparks, ring, burst, score pop, 35 ms hit-stop, bumps "score" |
| `fx.bad(x=None, y=None, text=None)` | a mistake: red flash, shake, falling red pop |
| `fx.big(x, y, text=None, color=None)` | a bonus: everything at once, bigger |
| `fx.burst(x, y, color, n=14, speed=70, ...)` | spray of pixels; `angle`, `spread` aim it |
| `fx.sparks(x, y, color, n)` / `fx.shards(x, y, color)` | streaks for cuts, tumbling bits for things broken |
| `fx.dust(x, y)` / `fx.splash(x, y)` / `fx.confetti()` | landing puff, water, celebration |
| `fx.ring(x, y, r0, r1, color)` | expanding circle |
| `fx.pop(text, x, y, color, scale=1)` / `fx.banner(text)` | text that punches in and floats up / a big centre call. Both are drawn with a dark outline. A new banner replaces one still showing at the same `y` |
| `fx.shake(trauma)` | add 0..1 trauma; offset is trauma squared, eases out |
| `fx.hitstop(secs)` | freeze `update` (not `draw`) for up to 0.2 s |
| `fx.flash(color, secs, alpha)` | whole-screen tint that fades |
| `fx.bump(name)` + `fx.bump_scale(name, base)` | make a HUD number jump when it changes |
| `fx.combo(window=1.5)` / `fx.break_combo()` | count a chain of hits; returns its length |

`rbg.juice` also has easing helpers: `ease_out_cubic`, `ease_out_back`,
`ease_out_elastic`, `punch(t)` (scale overshoot) and `squash(t)` (landing squash).

Text is upper case only: lower case input is drawn as capitals. The font holds
A to Z, 0 to 9, the Latvian letters Ā Č Ē Ģ Ī Ķ Ļ Ņ Š Ū Ž and `. , ! ? : ; - + / ( ) % ' " * = < >`.
The engine refuses to start a game whose `strings.toml` uses a character outside it.

Palette (`g.pal.NAME`, RGB tuples, same as the covers): `balsam` (30,26,28),
`daugava` (36,54,79), `tram` (63,111,168), `carmine` (158,43,53), `brick` (200,85,61),
`amber` (226,163,58), `verdigris` (95,168,143), `concrete` (142,140,132),
`plaster` (239,230,207), `white`. `g.pal.lite(c, f=0.35)` and `g.pal.dark(c, f=0.35)` give tints.

### Music

Each round gets a short chiptune loop written by the engine from the game's
mood: `music = "folk"` in `game.toml` (one of `bouncy`, `folk`, `lilt`, `chase`,
`polka`, `groove`, `march`, `frost`, or `off`). Each game id gets its own melody. `--no-music` turns
it off; the pause screen ducks it.

While a round plays, the scene also makes a quiet far-off sound every 4 to 9 seconds
(birds, a dog, gulls, a distant bell), picked per game in `sound.AMBIENCE`. A game sets
its own with `ambience = ["chirp", "dog"]` in `game.toml`, or silence with `ambience = []`.

## 6. Text table: `strings.toml`

```toml
[hud]
score = "PUNKTI"
time = "LAIKS {s}"

[practice]            # prompts for the practice screen, one per action in the manifest
CIRTIENS = "CĒRT AR ROKU!"
SPERIENS = "SPER!"
```

`ctx.t("hud.time", s=42)` gives `LAIKS 42`. A missing key is an error at load, not at play.

## 7. Running

```
uv run engine/run.py                         # full shell: join, menu, practice, game, results
uv run engine/run.py --game tirgus-cirtiens  # straight into one game as a guest, no practice
uv run engine/run.py --check                 # load every game, validate manifests, controls, strings
```

Options: `--render-scale N` (full screen on a very big display, see section 8), `--input keyboard|replay|realsense|webcam` (default keyboard), `--replay FILE`,
`--record FILE`, `--seed N`, `--window 1280x720`, `--windowed`, `--display N`, `--fullscreen` (default), `--practice`, `--mute`,
`--data FOLDER` (scores and profiles, default `data/` beside `engine/`), `--body 0.7`
(a smaller keyboard puppet, to test body scaling and recognition).

Tests: `uv run pytest engine/tests` (headless).

### Tools for tuning: `engine/tools`

```
uv run engine/tools/bot.py                          # a bot plays every game, 3 seeds each
uv run engine/tools/bot.py --game baravika --seeds 10
uv run engine/tools/bot.py --still                  # a player who joins and then never moves
uv run engine/tools/session.py info  s.jsonl        # what a --record file holds
uv run engine/tools/session.py moves s.jsonl        # every library move, when it fired
uv run engine/tools/session.py moves s.jsonl --game uz-kortockam   # as that game binds them
uv run engine/tools/session.py peaks s.jsonl        # how high, deep and fast the body really moved
uv run engine/tools/session.py play  s.jsonl --game uz-kortockam   # play a round with the recording
uv run engine/tools/movecheck.py                    # every move against a rough camera picture
uv run engine/tools/movecheck.py --profile webcam   # the same with no depth
uv run engine/run.py --noise webcam                 # play with the keyboard through that picture
```

- `movecheck` has a puppet perform every move as a child, an adult and a tall adult, near
  and far, and reads each performance twice: clean, and through `rbg.sources.noisy`
  (jitter, dropped frames, a wrist that jumps or goes missing, delay; the `webcam`
  profile also takes the depth away). It prints, per move, how many fires were lost, how
  many were invented, how late they came, and how many fire while the player only stands
  or fidgets. Run it after changing a detector. `--max-missed 0.1 --max-extra 2` makes it
  exit 1 over those limits. What it found so far is in `engine/CHANGES.md`: the frame
  rate matters far more than jitter, and quick moves (flap, kick, clap, lunge) start to
  go missing under 20 camera frames a second.
- `--noise good|normal|bad|webcam|room` wraps the keyboard puppet or a replay in the same
  faults, to feel a game through a rough picture with no camera on the desk.
- F1 in the running program shows frames a second on the screen and from the camera, and
  the engine's own milliseconds a frame (drawing + showing). The journal gets the same
  numbers once a minute as a `perf` line. Screen fine but camera low: the pose model is
  the slow part (`--model`), not the games.
- The bot presses, at random, the keys for the moves a game binds. It prints the score,
  how long the round took, the cost of a frame and what fired, and exits 1 on a crash.
  The same seed gives the same round, so a crash can be run again.
- `peaks` is the one to use after a session on the real camera: for each signal (jump
  rise, squat depth, hand speed, foot speed...) it shows how big this body's moves were
  and how many of them clear the library's default threshold. Too few: lower the
  parameter in `controls.toml`. Bumps while standing still that clear it: raise it.
- A `--record` file now also holds marks (a player registered, a round began with its
  seed, the result). `info` lists them. Playback skips them.
- `uv run engine/tools/stats.py` reads the play journal (`data/log/`, one line per event,
  no pictures and no skeletons) and prints which games are played, how long a round and a
  visit last, how many rounds end early and how busy each hour is. `--days 7` for a week.
- `rbg.headless.Round` runs one round with no window, for a game's own tests:
  `Round(spec, seed=3).run(source, seconds=120)` returns the Result.

### Keyboard and mouse stand-in

The keys move a puppet skeleton, and the real detectors read that puppet. So what
you see with the keyboard is what the camera path will do.

| Key | Puppet does | Typical move |
| --- | --- | --- |
| Space | jumps | jump |
| Down (hold) | squats, ramps to full depth in 0.25 s, stays while held | squat, stand on release |
| Left / Right | sidesteps one lane | lane |
| Q / E (hold) | leans left / right | lean |
| A / D | kicks with left / right foot | kick |
| F / R | flaps (medium / strong) | flap |
| G (hold) | arms out flat | arms_out |
| Mouse | moves the right hand (Tab switches the mouse to the left hand) | pointer; a fast drag is a swing |
| Left click or X | lunges the mouse hand at the camera | lunge |
| M | hand to mouth | hand_to_mouth |
| V (hold) | waves | wave |
| U (hold) | both hands up | hands_up, joining |
| B (hold) | both hands down low | hands_low |
| T (hold) | runs on the spot | run |
| C | claps | clap |
| Z (hold) | lifts the left foot | one_leg |
| H / Y (hold) | stretches the right / left hand high | reach |
| W / S | steps toward the camera / back | step |
| , / . (hold) | hands on a wheel, turned left / right | steer |
| O | a second person walks in beside the play area, or leaves | crowd |
| L (hold) / J | the bystander cheers with both hands up / jumps | crowd |
| I | the second person steps onto the play area (hold L there to join as player two), or back out | two players |
| F4 | the keys and the mouse move the second puppet instead of the first | two players |
| P | steps out of view / back | lost player, pause |
| Enter / Esc | confirm / back in the shell; Esc leaves a game | |
| F1 | tuning overlay: skeleton and every bound action | |
| F2 | camera debugging view: colour and depth picture, skeletons, frame rate, errors | |
| F3 | see-through figures of the people in view: menu screens only, games too, off | |

## 8. Running as an installation

```
uv run engine/run.py --kiosk --input realsense
```

`--kiosk` is for a cabinet nobody attends:

- Full screen, no mouse pointer. Esc does not quit; **Ctrl+Q** does.
- A registered player who does nothing in the menus for 75 seconds is let go, so the
  attract screen comes back for the next visitor. An error screen closes itself after
  8 seconds. A round that runs 15 minutes is taken to be stuck and ended.
- If the program crashes, the error goes to `data/crash.log` and the shell starts again
  with the same camera. Five crashes in ten minutes and it stops.
- `--turn-rounds 3`: after three rounds, when somebody is waiting, `app.turn_over` is
  true and the result screen may ask the player to make room.

Full screen and big displays: the engine starts in full screen (`--windowed` or
`--window 1280x720` for a window). With more than one display it opens on the biggest,
so an external monitor wins over a laptop's own screen; `--display N` picks one (0 is
the first). Drawing gets slower with the square of the picture size, so on a display
bigger than 1280x720 the engine draws at 1280x720 (scale 4, the sprites' own density,
so nothing is lost) and the graphics card enlarges it to fill the screen: a 4K monitor
costs the same as a small laptop. `--render-scale 3` lowers the drawing size further on
a slow computer; `--render-scale 6` draws at up to 1920x1080 on a fast one.

With or without `--kiosk`:

- **Demo tapes.** The best round of each game is kept in `data/demos/` (seed and skeleton
  numbers, no pictures) and can be played back exactly, because a game is a pure function
  of its seed and its player's moves. `app.reel` (`rbg.demo.DemoReel`) plays them one after
  another on its own layers; the attract screen shows `app.reel.frame()`. Forgetting a
  profile deletes that person's tape. For this to work a game must take all its
  randomness from `ctx.rng` and all its time from `dt`; the tests check every game.
- **The journal.** `data/log/YYYY-MM-DD.jsonl`, read with `engine/tools/stats.py`.
  `--no-journal` turns it off.

## 9. Camera input (first runs on real hardware under way)

```
uv sync --extra realsense                # or --extra camera for webcam only
uv run engine/run.py --input webcam      # any camera, distance guessed from body size
sudo .venv/bin/python engine/run.py --input realsense   # RealSense colour + depth
```

- The pose model is Ultralytics YOLO26 pose with tracking, picked at start by speed. See [Pose models](#pose-models) below.
- `realsense` needs `pyrealsense2`. On macOS use the community build `pyrealsense2-macosx` and start with `sudo .venv/bin/python engine/run.py --input realsense`: macOS only gives the library USB access as administrator. The engine opens the RealSense once in a child process first, so a crash in the library becomes a message.
- The camera is opened on the main thread before the window, which is what lets macOS show its camera permission prompt.
- `--debug` or F2 shows the camera debugging view. A camera that failed to open does not stop the program: the view comes up and says why.
- `webcam` needs no RealSense software and can read the D435's colour camera like any webcam. Every library move works with it. `lunge` reads the arm getting shorter instead of the hand's distance and also fires on a hand brought down fast, and `kick` asks for less speed. Distance is a guess from the size of the torso in the picture; the engine corrects it for bending forward (`frame.distance`) and reads a player's real height from the width of the head, so `player.child` works too.
- Hands raised to join that leave the top of the picture still join: a missing wrist is placed beyond the elbow as a straight arm would have it.
- A hand or foot the camera cannot find for a moment (behind the body, out of the picture) no longer loses the player: the joint keeps its last place against the hips, with confidence 0, and `pointer.tracked` goes False.
- Mount the camera level at about chest height. The player stands 1.4 to 3.8 m away, within 0.9 m of the centre line.
- `--record session.jsonl` saves what the camera saw (skeleton numbers only, no pictures); `--replay session.jsonl` plays it back.

### Pose models

The skeletons come from [Ultralytics](https://docs.ultralytics.com/tasks/pose/) YOLO pose
models, run with Ultralytics' tracker so that each person keeps an id from picture to picture.
They give the 17 COCO body points (nose, eyes, ears, shoulders, elbows, wrists, hips, knees,
ankles). The engine tries three sizes of YOLO26, listed biggest first in `AUTO_MODELS` in
`engine/rbg/sources/camera.py`:

| Model | Size | Why |
|---|---|---|
| `yolo26m-pose.pt` | medium | steadiest joints, needs a fast machine |
| `yolo26s-pose.pt` | small | the middle choice |
| `yolo26n-pose.pt` | nano | fastest, but its points jitter by several pixels |

**How one is picked.** With `--model auto` (the default) the engine goes down the list at
start. It loads each model, warms it up, times it on a 640x480 test picture and takes the
middle of five runs. The first one that needs 40 ms or less a picture (25 pictures a second,
`POSE_BUDGET`) is kept, so the biggest model that keeps up wins. A model that fails to load
or run is skipped with a line in the terminal. If none is fast enough, the fastest one
measured is used anyway. The camera source only fails when no model runs at all. The terminal
prints each timing and ends with `ready, pose model ... on ...`; the debugging view (F2)
shows the same name.

**Where it runs.**

- On a Mac each model is converted once to Core ML (half precision, 640 pixels) and runs on
  the neural engine, which is several times faster than PyTorch on the Mac's GPU. The
  converted `.mlpackage` is kept next to the weights, and the first conversion takes up to a
  minute a model. The order tried is medium, small, nano on Core ML, then nano on PyTorch as
  the last resort.
- Elsewhere the models run on PyTorch: on `cuda` when an NVIDIA card is there, otherwise on
  `cpu` (`mps` on a Mac for the last resort). If the model fails on the GPU the engine says
  so and goes on with the CPU.

**Choosing by hand.**

```
uv run engine/run.py --input webcam --model yolo26s-pose.pt    # one size, no timing contest
uv run engine/run.py --input webcam --model yolo11n-pose.pt    # any Ultralytics pose model
uv run engine/run.py --input webcam --model /path/to/my-pose.mlpackage   # a ready Core ML model
uv run engine/run.py --input webcam --device cpu               # PyTorch device: cpu, mps, cuda
```

A model named with `--model` is used whatever its speed, on PyTorch (or Core ML when the name
ends in `.mlpackage`). A bare file name is looked for in the models folder; a name with a
folder in it is used as given. `--device` only sets the PyTorch device; Core ML chooses the
neural engine itself. To change what `auto` tries, edit `AUTO_MODELS`.

**Where the weights come from.** Nothing is kept in the repository. The first time a model is
asked for, Ultralytics downloads its `.pt` file from its own releases, so the first camera
start needs the internet. The files land in `data/models/` (under `--data`) and later starts
use them from there, offline. Deleting that folder makes the engine fetch and convert them
again. The Ultralytics models are AGPL-3.0 licensed.

## 10. What the engine does for you

- Registration, recognition, the menu, practice, pause on a lost player, the result screen, name entry and the boards.
- Saving the score. A game never writes files.
- Window, scaling, frame timing, sound device.

Standing up, squatting or stepping aside never counts as leaving. The player is
lost only when the tracker cannot find their body.
