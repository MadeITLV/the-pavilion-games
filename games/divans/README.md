# Dīvāns

Moving day in a five-storey house with no lift. A sofa has to go up the stairwell past
everything the neighbours keep there, and the cat has decided to ride on it.
Plug-in for the shared engine (contract version 3).

Run it: `uv run engine/run.py --game divans`

It reads only where the
hands are in the picture, so a plain webcam is enough.

## Rules

- The sofa hangs between two carrying points. The player holds both ends, one in each
  hand. An end is as high as the hands are.
- The stairwell drifts past. Lamps, washing and pipes hang from the ceiling. Boxes, a
  pram and a bicycle stand on the floor. A doorway is both.
- The right end meets each thing first and the left end last, and the whole length in
  between has to get past: lift, then follow.
- A clean pass pays 10, by a whisker 15. Every 4 clean passes in a row raise the points,
  up to three times.
- A bump costs a cushion. There are three. With none left, the next bump wedges the sofa
  and the round ends. The first two things in the stairwell cost nothing.
- The cat slides when the sofa tilts too far, and off the end if it stays tilted. A floor
  reached pays 20, and 40 more if the cat rode the whole floor. A cat that slid off walks
  along and is back at the next landing.
- Sometimes two things come close together, one high and one low, and the sofa has to
  tilt. That is where the cat goes.
- Five floors of 12 seconds. Getting home pays 100, and 50 for every cushion left. Then
  the next house starts from the ground floor, faster and with things reaching further.
  Only dropping the sofa ends the round.
- The engine's difficulty dial sets the pace and how far things reach.
- People watching can cheer a cushion back (or 20 points if none is missing), once every
  12 seconds.

## Stand-in keys

| Key | Does |
| --- | --- |
| U (hold) | both hands up |
| mouse | moves the right hand |
| Y (hold) | left hand up |
| O, L | a bystander walks in, cheers |

## Files

- `rules.py` the rules, no engine (`uv run pytest divans` from `games/`). `carry()` in it
  is a careful carrier, used by the tests and by `tools/balance.py`.
- `game.py` the adapter and the drawing
- `strings.toml` every word on screen

Two players hold an end each of a longer sofa (`--players 2`, or a second person raises their hands in the menu).
