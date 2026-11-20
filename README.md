# The Pavilion Games

Original retro 8-bit style whole-body games set in 1990s Riga. You play with your
body in front of an Intel RealSense D435 (a keyboard stand-in is planned for
testing). Written in Python with pygame. All on-screen text is Latvian.

## Layout

```
engine/     shared engine. engine/README.md is the plug-in contract every game follows
games/      one folder per game, loaded by the engine as a plug-in
covers/     poster for each game, shown in the menu (covers/make_covers.py redraws them)
```

Each game folder holds `game.toml` (manifest), `controls.toml` (moves),
`strings.toml` (Latvian text), `game.py` (the engine adapter), `assets/` and a
pure rules module with its own tests.

## Status

This is an early snapshot. The engine code (`engine/run.py`, `engine/rbg/`) is
still being written, so only the contract is here and the games cannot be
launched through it yet. Each game's rules are tested on their own.

| Game | Folder | Rule tests |
| --- | --- | --- |
| Baravika | `games/baravika` | `cd games && python3 -m baravika.test_core` |
| Jumta balodis | `games/jumta-balodis` | `cd games/jumta-balodis && python3 -m unittest test_core` |
| Kanāla pīles | `games/kanala-piles` | `cd games && python3 -m pytest kanala-piles` |
| Pēdējais tramvajs | `games/pedejais-tramvajs` | `cd games/pedejais-tramvajs && python3 test_rules.py` |
| Tirgus cirtiens | `games/tirgus-cirtiens` | `cd games/tirgus-cirtiens && python3 test_core.py` |
| Uz kortočkām | `games/uz-kortockam` | `cd games/uz-kortockam && python3 -m pytest tools` |

Tirgus cirtiens can already be played with a mouse on its own:
`pip install pygame-ce && python games/tirgus-cirtiens/play.py`.
The example game `paraugs` is not in yet.

## Running (once the engine lands)

```
pip install pygame-ce
python engine/run.py                    # full shell
python engine/run.py --game baravika    # straight into one game
python engine/run.py --check            # validate every game
```
