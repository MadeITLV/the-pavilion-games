# The Pavilion Games

Šīs ir ar MI palīdzību radītas spēles, kuras izstrādāju priekš mājas ballītes (tematika Paviljona Rotaļas, 90tie). Iedvesmas par spēļu mehānikām nāca no klasiskām spēlēm, bet ar interaktīvu pilna ķermeņa pieredzi. Šādā veidā demonstrēju, ka var atrast jaunas un jautras pieejas vecām aizmirstām spēlēm ar pielāgotu pieredzi katra nepieciešamībām. Oriģināli bija paredzēts ar Realsense D435 uz statīva, lai atvieglotu  darbību sliktā apgaismojumā, bet paliku tīri pie webcameras supporta. Laists un testēts uz Macbook Pro 13" M1.

<p align="center">
  <img src="docs/media/pedejais-tramvajs.gif" width="49%" alt="Pēdējais tramvajs, one player: the hare jumps over puddles and ducks under signs to catch the last tram">
  <img src="docs/media/jumta-balodis.gif" width="49%" alt="Jumta balodis, one player: flap your arms to fly the pigeon across the Riga rooftops">
</p>
<p align="center">
  <img src="docs/media/rita-rosme-2p.gif" width="49%" alt="Rīta rosme, two players: both do the radio's morning exercises, each counting their own reps">
  <img src="docs/media/goda-sardze-2p.gif" width="49%" alt="Goda sardze, two players: two honour guards take the officer's poses and stand like stone">
</p>
<p align="center"><sub>One player on top (Pēdējais tramvajs, Jumta balodis), two players below (Rīta rosme, Goda sardze).
On the left of each GIF is the body in front of the camera and the move it is making; the game reacts to that move.
Recorded from the real engine with <code>tools/demo.py</code>: a bot moves the keyboard stand-in's body, so every move goes through the same body detectors a camera feeds.</sub></p>

## Context

Original retro 8-bit style whole-body games set in 1990s Riga. You play with your
body in front of an Intel RealSense D435, or with a keyboard and mouse stand-in.
Written in Python with pygame. All on-screen text is Latvian.

## Start

Needs [uv](https://docs.astral.sh/uv/); it fetches Python 3.11 or newer itself.

```
uv sync                                  # make .venv (add --extra camera or --extra realsense)
uv run engine/run.py                     # full shell: join, menu, game, results (full screen, biggest display)
uv run engine/run.py --windowed          # the same in a 1280x720 window
uv run engine/run.py --game baravika     # straight into one game
uv run engine/run.py --check             # load and validate every game
```

Hold **U** for two seconds to join (a second player joins from the menu: **O**, **I**, then hold **L**; `--one-player` turns that off), point with the mouse, Enter to pick a game.
The full key list and the camera setup are in [engine/START.md](engine/START.md).

## The games

| | | |
| --- | --- | --- |
| <img src="docs/media/shots/pedejais-tramvajs.png" alt="Pēdējais tramvajs"> | <img src="docs/media/shots/jumta-balodis.png" alt="Jumta balodis"> | <img src="docs/media/shots/skvakika.png" alt="Skvaķikā"> |
| **Pēdējais tramvajs** (1p). Run for the last tram: jump the puddles, squat under the signs. | **Jumta balodis** (1p). Flap your arms to fly a pigeon across the rooftops to the golden rooster. | **Skvaķikā** (1p). Hold a deep squat by the Central Market and crack sunflower seeds. |
| <img src="docs/media/shots/baravika.png" alt="Baravika"> | <img src="docs/media/shots/mikrins.png" alt="Mikriņš"> | <img src="docs/media/shots/tirgus-cirtiens.png" alt="Tirgus cirtiens"> |
| **Baravika** (1p). Walk a pine forest, sidestep to a mushroom and squat to pick it. | **Mikriņš** (1p). Steer a route minibus with your hands held up like a wheel. | **Tirgus cirtiens** (1 or 2p). Chop the goods the market tante throws at you. |
| <img src="docs/media/shots/kanala-piles.png" alt="Kanāla pīles"> | <img src="docs/media/shots/goda-sardze.png" alt="Goda sardze"> | <img src="docs/media/shots/rita-rosme.png" alt="Rīta rosme"> |
| **Kanāla pīles** (1 or 2p). Grab ducks out of the canal to meet each hour's norm, and leave the swan alone. | **Goda sardze** (1 or 2p). Honour guard at the Freedom Monument: take the pose, then do not move. | **Rīta rosme** (1 or 2p). Morning exercises called by a radio in the courtyard. |
| <img src="docs/media/shots/lastekas.png" alt="Lāstekas"> | <img src="docs/media/shots/divans.png" alt="Dīvāns"> |
| **Lāstekas** (1 or 2p). Snap icicles off the eaves and step out from under the falling ones. | **Dīvāns** (1 or 2p). Carry a sofa up five floors of stairwell, with the cat riding on it. |

## Two players

Six of the games can be played by two people side by side: Tirgus cirtiens, Kanāla pīles,
Goda sardze, Rīta rosme, Lāstekas and Dīvāns. The other five stay one-player games, and a
second person in front of the camera counts as the crowd and can cheer.

- **Joining.** Once the first player is in, a second person steps into the play area and
  raises both hands, just as the first one did. That works any time no round is on. With the
  keyboard stand-in: **O** brings a second puppet in, **I** walks it onto the play area,
  then hold **L** to join. **F4** hands the keys and mouse to the second puppet.
- **Starting.** If two players are registered when a two-player game starts, the round is
  for two; otherwise it is the usual one-player round. `--one-player` turns joining off,
  and `uv run engine/run.py --game rita-rosme --players 2` goes straight into a round for two.
- **How each game shares.** Each player has their own score, and two-player rounds keep a
  board of their own.
  - Tirgus cirtiens: four hands at one counter and one till, and the goods come faster.
  - Kanāla pīles: four hands in the same canal, one basket, and the ducks come closer together.
  - Goda sardze: a guard on each side of the monument, the same commands, their own stars. A post both hold pays both a bonus.
  - Rīta rosme: each counts their own reps; a remark comes only when both fall short.
  - Lāstekas: side by side under the same roof, each with their own hats. One who runs out is out, the other plays on.
  - Dīvāns: one player at each end of a longer sofa.

## Layout

```
engine/     shared engine and launcher. engine/README.md is the plug-in contract
games/      one folder per game, loaded by the engine as a plug-in
tools/      photo-to-sprite tool and the pass that digitizes the games' sprites
covers/     poster for each game, shown in the menu (covers/make_covers.py redraws them)
```

Each game folder holds `game.toml` (manifest), `controls.toml` (moves),
`strings.toml` (Latvian text), `game.py` (the engine adapter), `assets/` and a
pure rules module with its own tests. `games/paraugs` is a tiny example to copy.

## Tests

| What | Command |
| --- | --- |
| Engine | `uv run pytest engine/tests` |
| Baravika | `cd games && uv run python -m baravika.test_core` |
| Jumta balodis | `cd games/jumta-balodis && uv run python -m unittest test_core` |
| Kanāla pīles | `cd games && uv run pytest kanala-piles` |
| Pēdējais tramvajs | `cd games/pedejais-tramvajs && uv run test_rules.py` |
| Tirgus cirtiens | `cd games/tirgus-cirtiens && uv run test_core.py` |
| Skvaķikā | `cd games/skvakika && uv run pytest tools` |
| Goda sardze | `cd games && uv run pytest goda-sardze` |
| Lāstekas | `cd games && uv run pytest lastekas` |
| Rīta rosme | `cd games && uv run pytest rita-rosme` |
| Dīvāns | `cd games && uv run pytest divans` |
| Mikriņš | `cd games && uv run pytest mikrins` |

`uv run tools/balance.py` lets bots play every game and prints round length and
score by skill; run it before and after changing a rule. `uv run tools/shot.py GAME`
saves headless screenshots, and `uv run tools/demo.py GAME` records a GIF of a bot playing
(`--players 2` for two; needs ffmpeg). `docs/gameplay-log.md` records why the rules are as they are.

Scores and profiles are kept in `data/rbg.sqlite`, which is not checked in.

## Licences and credits

Copyright (C) 2026 RonnyLV. The code is free software under the GNU Affero General Public License,
version 3 ([LICENSE](LICENSE)). It comes with no warranty.

The pictures made from photographs stay under the terms of their sources:
the photographs behind the digitized sprites are credited in [CREDITS.md](CREDITS.md) (CC BY 2.0).
The packages the games depend on and their licences are in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
Camera input uses Ultralytics YOLO, which is AGPL-3.0.
