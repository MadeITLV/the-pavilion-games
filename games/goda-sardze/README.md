# Goda sardze

The honour guard at the Freedom Monument. The officer calls a pose, you take it,
and then you stand like stone while tourists, a child with a balloon and a pigeon
try their best. The one game here that is about *not* moving.
Plug-in for the shared engine (contract version 2).

Run it: `uv run engine/run.py --game goda-sardze`

The guard on the screen is your own body, joint for joint. The pose to take is
drawn behind it as a see-through shape, so nobody has to read to play.

| Command | Pose | Stand-in key |
| --- | --- | --- |
| MIERĀ! | stand to attention | nothing |
| ROKAS AUGŠĀ! | both hands above the head | hold U |
| ROKAS SĀNOS! | both arms out flat | hold G |
| PIETUPIES! | squat (once a round, in the second half) | hold Down |
| SVERIES PA KREISI! / PA LABI! | lean | hold Q / E |
| SVEICINI! | a hand at the brow | move the mouse hand to the cap |

## Rules

- Eight posts. Each one: take the pose in time (quicker pays more), then hold it
  without moving until the bar is full. Holds get longer, 2.6 s up to 4.6 s.
- Moving, leaving the pose or being too slow costs one of three stars.
  With no stars left the guard is relieved of duty.
- Every hold kept in a row pays more than the last. Standing really still pays KĀ AKMENS.
- After the eighth post the guard changes: a bonus, and more for every star left. Then
  the next watch starts with a longer order and less time for each move. Only losing
  every star ends the round.
- The people standing behind the player are in the picture too, along the bottom edge.
  If they cheer or jump during a hold and the guard keeps still, it pays PUBLIKA NEPIEVEICA.
  With the keyboard: O brings a bystander, hold L to make them cheer.
- The engine's difficulty dial (`ctx.flow`) lengthens holds and shortens the time to
  take a pose for players who manage, and pays them more.

## Files

- `rules.py`: every rule and number, no engine in it. `test_rules.py`: `cd games && uv run pytest goda-sardze`.
- `game.py`: the engine wrapper and all drawing. People and the scene are drawn in code;
  the pigeon is the only image.
- Stillness comes from the engine's `still` move (`NEKUSTIES` in `controls.toml`).
  If the real camera calls a still player moving, raise its `limit` there.

Two players stand guard on either side of the monument and get the same commands (`--players 2`). Each has their own stars; a post both hold pays both a bonus, and one who is dismissed leaves the other to go on alone.
