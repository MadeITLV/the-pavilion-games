# The Pavilion Games

Šīs ir ar MI palīdzību radītas spēles, kuras izstrādāju priekš mājas ballītes. Iedvesmas par spēļu mehānikām nāca no klasiskām spēlēm, bet ar interaktīvu pilna ķermeņa pieredzi. Šādā veidā demonstrēju, ka var atrast jaunas un jautras pieejas vecām aizmirstām spēlēm ar pielāgotu pieredzi katra nepieciešamībām. Oriģināli bija paredzēts ar Realsense D435 uz statīva, lai atvieglotu  darbību sliktā apgaismojumā, bet paliku tīri pie webcameras supporta. Laists un testēts uz Macbook Pro 13" M1.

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
saves headless screenshots. `docs/gameplay-log.md` records why the rules are as they are.

Scores and profiles are kept in `data/rbg.sqlite`, which is not checked in.

## Licences and credits

Copyright (C) 2026 MadeITLV. The code is free software under the GNU Affero General Public License,
version 3 ([LICENSE](LICENSE)). It comes with no warranty.

The pictures made from photographs stay under the terms of their sources:
the photographs behind the digitized sprites are credited in [CREDITS.md](CREDITS.md) (CC BY 2.0).
The packages the games depend on and their licences are in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
Camera input uses Ultralytics YOLO, which is AGPL-3.0.
