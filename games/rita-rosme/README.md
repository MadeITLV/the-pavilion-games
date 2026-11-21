# Rīta rosme

Half past six in a courtyard between panel houses. A radio on a windowsill calls the
morning exercises, and everybody in front of the camera does them.
Plug-in for the shared engine (contract version 3).

Run it: `uv run engine/run.py --game rita-rosme`

This is the group game: it uses every move the engine knows, one at a time, so nobody
has to learn anything beforehand. The notice board on the right shows the exercise.

## Rules

- The radio names an exercise (1.8 s to read it), then counts it for 6 seconds.
- Every repetition pays 10 points. Reaching the norm pays 30 more and a TEICAMI!
- Seven exercises a round: a warm-up, then hard and gentle in turn, with one rest in
  the middle (stand on one leg, or stand still and breathe). Nothing comes twice.
- The last 7 seconds are the free programme: any move at all pays 5 points.
- Once a round the radio crackles in the middle of a lively exercise and the music cuts
  out: STOP! Stand still for 2.6 seconds and get 40 points, then the exercise carries on.
- Only the exercise that was called counts, so flailing does not help before the end.
- The courtyard is everybody watching. The more they move and cheer, the more neighbours
  come to their windows and the more every repetition is worth, up to double.
- The norm follows the engine's difficulty dial: 70% for a beginner, 130% for a regular.

One or two players, each counting their own repetitions. After the free programme the radio starts a new programme with
higher norms. An exercise done at under half the norm earns a remark (the very first
exercise is forgiven), and three remarks end the round. With two, a remark comes only when both fall short. Nothing else ends it.

## Exercises

| Radio says | Move |
| --- | --- |
| ROKAS AUGŠĀ UN LEJĀ | both hands up and down again |
| SIT PLAUKSTAS | clap |
| LIECIES PA KREISI, PA LABI | lean left, lean right |
| LĒKĀ | jump |
| PIETUPIENI | squat |
| SKRIEN UZ VIETAS | run on the spot |
| SPER AR KĀJU | kick |
| VICINI ROKAS | flap both arms |
| CEL CELI UN TURI | lift one knee and hold it |
| STĀVI MIERĀ UN ELPO | stand still |

## Stand-in keys

U hands up, C clap, Q / E lean, Space jump, Down squat, T run, A / D kick, F flap,
Z one leg. Standing still is doing nothing. O brings a bystander in, L makes them cheer.
`controls.toml` has the full list.

## Files

- `rules.py` the rules, no engine (`uv run pytest rita-rosme` from `games/`)
- `game.py` the adapter and the drawing
- `strings.toml` every word on screen
