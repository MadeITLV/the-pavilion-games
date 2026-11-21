# Polish log: visuals, game feel and sound

What changed in the look, feel and sound of the games, and why. Newest first.

## Round 1: shared juice and sound (engine)

- **`engine/rbg/juice.py`, `ctx.fx`.** Every game had grown its own half
  version of screen shake and pop-up text (jumta-balodis, tirgus-cirtiens,
  uz-kortockam each differ). One shared module gives all games the same
  vocabulary: particle bursts, sparks, dust, splashes, shards, confetti,
  expanding rings, score pops that punch in, trauma-based shake that eases out
  instead of jittering, hit-stop (a 30 to 80 ms freeze that makes a hit feel
  solid) and screen flashes. Presets `good`, `bad` and `big` give one-call
  reactions so every game rewards a body move the same recognisable way.
  Effects use their own random stream so seeded rounds and replays are unchanged.
- **Hit-stop is driven by the engine**: `App.do_play` skips `Game.update` while
  `fx.frozen`, but keeps drawing, so the moment of contact reads clearly.
- **Sound: pitch variants.** Built-in sounds now come in three pitches picked at
  random; the same "hit" 30 times a minute no longer drills in. Sounds are
  synthesised with slides, decay and noise, and there are 16 new ones (`pop`,
  `whoosh`, `chop`, `splash`, `thud`, `quack`, `bell`...).
- **Combo notes.** `ctx.combo_sound(n)` climbs a pentatonic scale with each hit
  in a chain: the oldest trick for making a streak feel like it's building.
- **Music.** Each round gets an 8-bar chiptune loop written at runtime from the
  game's mood (folk for the forest, polka for the market, chase for the last
  tram...), with its own melody per game. It is made in a background thread in
  under half a second, ducks on pause, and stops at the result screen. No audio
  files are added to the repo. `--no-music` turns it off.

## Round 1b: a hint of an arcade tube

- **`--crt soft` (default).** A faint dark line on every lo row and a soft
  vignette over the whole picture, made once per window size and blitted in
  `G.present`. It ties the photo-digitized sprites and the flat 8-bit
  backdrops together, so they read as one picture on one old screen.
  `--crt off` gives clean pixels.
