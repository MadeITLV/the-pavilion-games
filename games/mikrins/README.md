# Mikriņš

Riga, the nineties. You drive a route minibus, the mikriņš, down a cobbled street.
It stops for nobody: people at the kerb jump in if you pass close enough.
Plug-in for the shared engine (contract version 3).

Run it: `uv run engine/run.py --game mikrins`

The only steering game in the pavilion. The one control is both hands held up like a
steering wheel, read from the flat picture, so a plain webcam is enough.

## Rules

- The minibus goes where the wheel points and stays there while you hold it. Wheel
  straight (or hands down) is the middle of the street, wheel turned right is the right
  kerb. It steers by position and not by rate, so the delay of a camera cannot make it
  weave from side to side.
- The crash box is a little narrower than the minibus looks, so a scrape is forgiven.
- People wave at the right kerb. Pass along the kerb and they are in: 20 a head. Every
  pickup in a row without leaving anybody behind pays 5 more, up to 40.
- After two pickups in a row (and 14 seconds in) some people wait at the far kerb, across
  the rails. They pay 20 more a head, and the whole street is in between. Miss somebody
  and they stop coming until the next two in a row, so a new driver never sees them.
- A pothole shakes one passenger out.
- A slow car or a tram costs a hubcap. There are three, and with none left the next crash
  ends the shift. The first crash in the first 20 seconds is only a warning.
- Passing a car by a hair pays 5.
- Traffic that drives close together never takes more than two of the four lanes, and
  nothing is ever at the kerb exactly when people are, so every fare can be had.
- Every 60 seconds comes the last stop of a run: 10 for every passenger still aboard and
  50 for every hubcap. Then the next run starts, faster and with a busier street. There
  is no last run: only a wreck ends the shift.
- The street gets faster through the shift. The engine's difficulty dial sets the speed
  and how thick the traffic is.
- People watching can cheer a green wave: all traffic ahead pulls over for 4 seconds.

## Stand-in keys

| Key | Does |
| --- | --- |
| , (hold) | hands on the wheel, turned left |
| . (hold) | hands on the wheel, turned right |
| O, L | a bystander walks in, cheers |

## Files

- `rules.py` the rules, no engine (`uv run pytest mikrins` from `games/`). `driver()` in
  it is a sensible driver, used by the tests and by `tools/balance.py`.
- `game.py` the adapter and the drawing: the street from behind the minibus
- `strings.toml` every word on screen
