# Jumta balodis

A pigeon in an ushanka carries a slice of rye bread across Riga to the golden
rooster. Plug-in for the shared engine (contract version 1, see `engine/README.md`).

Run: `python engine/run.py --game jumta-balodis`

| Action | Move | Stand-in key | Does |
| --- | --- | --- | --- |
| VICINI | flap | F (medium), R (strong) | Rise. A bigger flap lifts more |
| PLANE | arms_out | G (hold) | Glide: the fall slows right down |
| TUPIES | squat | Down | Drop a "present". Only works after eating seeds, makes the pigeon lighter, +50 on a Zhiguli |

Rules in short: seeds are +10 each and each makes the pigeon heavier. Flying
close over a chimney sweep gives luck (+25). The first hit only knocks the hat off; luck, if the
pigeon has it, is spent before the hat. A hit with neither ends the flight.
The wires above a chimney never end a flight: they throw the pigeon back down and shake
two seeds out of it. The rooster stands 540 m away, where Vecrīga ends: passing it
pays +150, and +50 more with the hat still on. The flight goes on after it, round the
districts again and faster, until something ends it. There is no time limit.
Every new district gives a lost hat back. The cat reaches 11 units above its chimney. Gulls fly at the height
the pigeon had when they set off. Carpet dust blows the pigeon up or down.
The score is metres flown + seeds x 10 + bonuses. Districts change every 180 m:
Āgenskalns, Akmens tilts, Vecrīga.

Files: `core.py` rules only (all tuning numbers at the top), `game.py` engine
adapter and drawing, `make_assets.py` redraws every sprite in `assets/`,
`test_core.py` rule checks (`python -m unittest test_core` inside this folder).
