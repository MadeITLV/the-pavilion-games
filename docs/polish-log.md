# Polish log: visuals, game feel and sound

What changed in the look, feel and sound of the games, and why. Newest first.

## Round 2: every game reacts to every move

Each game's adapter now turns what happens into effects and sound through
`ctx.fx`, so a body move always gets an answer within a frame:

- **Baravika**: picks spray into the basket with a "+1" pop and a climbing
  combo note (KOMBO banner at 5/10/15), fly agaric empties the basket as
  flying shards, the giant baravika gets a staged grab, pull and lift, side
  steps throw moss dust, a jar sealed to the cellar rings green, music hurries
  in the last 15 s.
- **Kanāla pīles**: catches splash and pop at the basket, golden duck sheds
  sparkles and ends in confetti, swans hit hard (hit-stop, feathers), the
  countdown and whistle have sound and flashes.
- **Tirgus cirtiens**: cuts throw sparks and shards in the fruit's own
  colours, double cuts freeze a beat longer, kicks thud with floor dust, the
  kettlebell is a red flash and a shake, dishes are big moments, the closing
  sale hurries the music, the last ten seconds tick up in pitch.
- **Pēdējais tramvajs**: take-off dust and a stretch, landing squash, clean
  dodges climb a combo scale, near misses flash a red "!", boarding the tram
  is confetti.
- **Jumta balodis**: feathers per flap scaled by its strength, wind streaks
  while gliding, seeds chain into combo notes, luck sparkles around the
  pigeon, districts arrive as banners.
- **Uz kortočkām**: every seed cracks with a shell spray and combo note,
  every 10 s held gets a banner, lost stripes freeze and flash, the LĪNIJA
  label got a backing so it no longer runs into the windows.

Rules modules only gained an `events` list (Baravika, Tirgus) recording what
happened where; gameplay is unchanged and all game tests pass. The
stand-alone runners (`baravika/preview.py`, `tirgus-cirtiens/play.py`) draw
the effects too. Uz kortočkām's shell particles now draw from the effects'
random stream, so a given seed plays differently than before.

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

## Round 3a: jingles in each game's own key

- **`Sound.sting(mood, kind)`**: a short phrase written in the game's mood
  scale and lead sound. `start` plays as the round begins (a rising call, so
  the player hears "go" in the same voice the music then takes up), `win` on a
  new record and `end` otherwise replace the generic fanfare/coin at the
  result, and `lose` is there for games that end in a fall. The ending now
  sounds like it belongs to the game you just played.
