# The Pavilion Games

Original retro 8-bit style whole-body games set in 1990s Riga. You play with your
body in front of an Intel RealSense D435, or with a keyboard and mouse stand-in.
Written in Python with pygame. All on-screen text is Latvian.

## Start

Python 3.11 or newer.

```
python3 -m pip install pygame-ce
python3 engine/run.py                    # full shell: join, menu, game, results
python3 engine/run.py --game baravika    # straight into one game
python3 engine/run.py --check            # load and validate every game
```

Hold **U** for two seconds to join, point with the mouse, Enter to pick a game.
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
| Engine | `python3 -m pytest engine/tests` |
| Baravika | `cd games && python3 -m baravika.test_core` |
| Jumta balodis | `cd games/jumta-balodis && python3 -m unittest test_core` |
| Kanāla pīles | `cd games && python3 -m pytest kanala-piles` |
| Pēdējais tramvajs | `cd games/pedejais-tramvajs && python3 test_rules.py` |
| Tirgus cirtiens | `cd games/tirgus-cirtiens && python3 test_core.py` |
| Uz kortočkām | `cd games/uz-kortockam && python3 -m pytest tools` |

Scores and profiles are kept in `data/rbg.sqlite`, which is not checked in.
