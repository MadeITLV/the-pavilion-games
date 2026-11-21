# Polish log: visuals, game feel and sound

What changed in the look, feel and sound of the games, and why. Newest first.

## Round 12: the endless moments get their celebrations

Every game now runs until the player fails, and the points where a round used to end
(a new day, a new watch, the depot, spring) were left as plain notes. This round dresses
each of them, sharpens the feedback R found weak, and makes the HUDs readable over the
photo backdrops. No rule or difficulty number changed. Draw time at full-screen scale is
the same as before for every game (0.7 to 1.9 ms); several first-frame hitches are gone.

- **Engine.** A round no longer cuts to the result: its last frame dims under SPĒLES
  BEIGAS for 0.8 s and the replay and result fade up. A round fades in from dark. Pause
  beeps, ticks its countdown and comes back with AIZIET!. Every `fx.pop` and `fx.banner`
  has a dark outline and fades by transparency (one cached picture per word, not one per
  frame); `g.text` takes `outline=` and `alpha=`. The font cache no longer empties itself
  in one frame, the full-screen scale goes straight into the window, and the best-moment
  data is weighed as it arrives instead of all at round end. Details in engine/CHANGES.md.
- **Tirgus cirtiens.** A new market day opens with a flash, confetti, a bell and the day's
  number. Hand streaks are tapered ribbons with a dark edge and a white-hot head, and each
  cut flashes a thin white line through the good along the swing.
- **Jumta balodis.** The rooster's homecoming band hangs high behind the chimneys instead
  of across the flight, ends with LIDO TĀLĀK!, and each further lap is named.
- **Uz kortočkām.** Closing time has the screen to itself: TIRGUS SLĒDZAS!, shutters down
  and up, bulbs under the awnings, lit windows and a darker sky for the night market.
- **Goda sardze.** Every pose clicks in; a salute gets sparks, rings, a bell, a short
  hit-stop and the officer saluting back, and a ring at the brow shows where the hand
  goes. The change of the guard has a banner, relief guards marching past and the watch's
  eight posts as pips under the stars.
- **Lāstekas.** Spring melts every hanging icicle, puts sun on the house and names the
  winter just ended. The clock reads LĪDZ PAVASARIM and the HUD sits on plates.
- **Rīta rosme.** The three remarks are boxes that are always on screen; a remark stamps a
  red cross. A new programme gets a banner and all the neighbours exercising. The rep
  counter is bigger and stands clear of a raised arm.
- **Dīvāns.** A sofa brought home gets IENESTS!, the cushions paying out one by one and
  the next house called in. Losing a cushion and wedging the sofa have dust, a hit-stop
  and a crunch. The sheared sofa draws in fewer blits.
- **Mikriņš.** The last stop is a celebration with passengers hopping off and the next run
  called in; the last five seconds tick; a lost hubcap blinks red.
- **Baravika.** A new day punches in with the basket flying to the jar counter; the ŠODIEN
  line is on a plate and turns red only while the norm is short. HUD text has shadows.
- **Kanāla pīles.** The norm banner fits the screen and the warden's ducks fly into the
  basket. A catch has a white ring, a small shake and a bigger PĒK! above the fist.
- **Pēdējais tramvajs.** Each depot has a burst, confetti and its number, and leaving it
  calls ĀTRĀK!. A 20 ms hitch on the first frame (a per-pixel window scan) is gone.

Not checked on a real camera or by ear: everything was judged from headless screenshots
and bot runs.
## Round 10o: Mikriņš drives a RAF

The player's minibus is now a RAF-2203 "Latvija", the Riga route taxi, instead of
a Mercedes van. Open Images has no CC BY photo of one, so it is rebuilt from photo
parts in the same digitized style: a cream body with a red band and rounded roof
corners (a real van panel's paint grain, recoloured), a big rear window, small
round tail lamps with amber indicators, a chrome bumper and tyres cut from an
old car's back. Same size, place, lean and rattle; the route "M" and the heads of
the passengers still show in the rear window.

## Round 10z: a clean Zhiguli and a hat with ear flaps

The car's rally number plate and stickers are painted off the photo (filled with
the door colour around them) before it is cut out, so a rerun of
`tools/digitize_games.py` keeps the door clean; the drawn wash sparkles are now
found at full size, so they survive the move onto the pixel grid. The pigeon's
hat is a 1950s children's flap hat from a museum photo, its ear flaps hanging
down beside the head, in place of the shapeless pile of fur hats.
## Round 10n: Mikriņš' cars are Volgas

The cars ahead of the minibus are now a real Soviet GAZ-21 Volga from behind, in
the same four paints and at the same widths. The photo is taken from the
car's rear corner: its tail (fins, lamps, boot, bumper) is warped square as one
plane, the rear window is warped from its near half and mirrored, the number
plate is painted over, and the sky's reflections on the black paint take the
new colour too.
## Round 11x: Lāstekas moves to a Jugendstil house

The palace behind the icicles is gone. Lāstekas' wall is now an old apartment
house of the Riga kind: a Jugendstil block in Trondheim, four storeys of flats
with a stair gable over a row of arched shop windows, photographed in winter.
The photo is squared up with a perspective transform, the next house's shadow is
lifted off the plaster, the tram wires are taken out, and the front is rebuilt
bay by bay (the evenly lit left wing stands mirrored for the right) to the
screen's width, with the stair gable behind the player. It keeps the plaster-grey
grade, the sun's amber version and a few windows lamplit behind their curtains.

## Round 11: Jumta balodis comes home

Reaching the golden rooster now feels like an arrival: the band swings in with
bunting, the title grows in with a bounce, a wide ring and confetti go off, and
church bells ring the pigeon home one note at a time with sparks off the rooster.
Flying into the wires crackles (the `static` built-in), sparks and flashes briefly
instead of a plain thud.
## Round 10x: Dīvāns and Rīta rosme get photographed homes

Dīvāns: the sofa is now an old fringed two-seater from a photo, recoloured to the
game's red and made long and low (arms kept, seat stretched, back pressed down). It
is sheared, one lo column at a time, along the line between the carrying hands, so
it tilts with them and keeps exactly the upright thickness the rules use. The
mustard cushions, the cat (a black cat sitting, a walking one when it slides or
strays), the boxes, the pram (piled with boxes up to its height in the rules), a
bicycle stood up on its back wheel and the lamp shade are digitized photos, each
stretched to the exact box of its obstacle and flashing red when hit. The doors and
landing windows of the stairwell are photographed too. The washing, the pipe and
the doorway stay drawn.

Rīta rosme: the house is a real panel block (Lasnamäe), rebuilt panel by panel from
one photo so every window sits where the game puts its neighbours; their glass is
left open and the lit or dark pane and the neighbour are drawn behind it. The
courtyard grass and paved strip come from the same photo, and the radio on its
sill is an old transistor radio that still bounces, rattles and shows static on
its speaker during STOP!. Made by `tools/digitize_homes.py`.
## Round 10m: Mikriņš drives down a photographed street

Mikriņš' street is now digitized photographs instead of block art
(`tools/digitize_mikrins.py`, photos in CREDITS.md). The minibus is a white van
seen from behind (given a rear window for the passengers' heads), still leaning,
rattling and jumping as before; the cars are one old sedan from behind in four
paints, the tram a red and cream streetcar head-on, the potholes a real
water-filled pothole, and both kerbs' stops get a round "H" plate on a taller
post, above the heads of the people waiting (who stay drawn). Each picture is
drawn exactly as wide as the rules' th.half, so what you see is what you steer
around. House fronts are photographed facades, scaled once per size step and
kept, and real old-town spires stand on the horizon. The steering wheel and
hubcap counter moved to the hd layer so passing traffic never covers them.
## Round 10y: Jumta balodis' animals and things are photographed too

The pigeon's four frames come from one photo of a flock in flight: four birds
at four points of the wing beat, all shrunk by the same amount and pinned by the
beak to the same spot, so the head stays put while the wings move and the fur
hat (a real ushanka from a market stall) sits on it in every frame; the bread
in the beak follows. The gulls, a black cat (its yellow eyes enlarged so they
survive the shrink, painted shut for the blink, a real paw raised for the
swipe), the rooster on the spire (the drawn rod and ball kept), a Polski Fiat
125p as the Zhiguli (the drawn wash sparkles and splat laid on), a sunflower
seed, a meringue as the present and a feather are digitized photos as well,
all from `tools/digitize_games.py`. Every canvas size and anchor is unchanged.
The new options there (`pin`, `place`, `eyes`, `paw`, `keep_below`,
`pale_from`, `drop_dark`, `tint`, `grey`, `lift`, `--only`) are general. The
rooftop layers are now in its SKIP list, so a rerun leaves them alone.

## Round 10x: Jumta balodis gets photographed rooftops

The roofs, chimneys and skyline of Jumta balodis were flat drawn blocks. They
are now digitized photos (Open Images, CC BY 2.0), made by
`tools/digitize_rooftops.py`: a side-on pantile roof that tiles sideways,
brick chimneys with a stone slab (the shaft fills exactly the gate's 18 units,
the slab overhangs 2 like the drawn cap did), the grannies' walls as a
plastered facade with windows and a tile eave, courtyards with a back wall in
deep shadow, the Daugava under the bridge with long glints, and the near
clouds as photographed cumulus puffs. The far houses are skylines cut out of
photos as hazy silhouettes: wooden houses and chimneys in Āgenskalns, half-timbered
roofs, two spires and a green tower in Vecrīga, a low far bank from the
bridge; each district's strip starts where the district starts in front.
Collision shapes are unchanged; every layer is a cached image blitted (with a
clip) each frame.

## Round 9b: Rīta rosme's STOP! moment

When the radio crackles, it now sounds like it (new built-in `static`), rattles
and throws off sparks of static, and the neighbours in the windows freeze
mid-move with the player. While the player holds still, a soft tick rises every
half second and a ring beside each player closes; a player who moves gets a red
cross instead. Holding all the way rings a chime.
## Round 10k: Kanāla pīles' canal is photographed

The canal's drawn blocks give way to digitized photos (`tools/digitize_canal.py`):
a row of old town houses along the far bank, sliced from photos of Grund, Nyhavn
and a Tallinn lane and dimmed to the dusk (the sky behind them is cut away, so the
clouds still drift past, and some of their windows light up and go dark), willows
cut out of a park photo, a granite embankment wall, setts and grass on our bank.
The water is a river's ripples mapped to five palette blues, kept calm so the ducks
and hands stand out, and it drifts slowly to the right with the flow (one cached
strip, blitted at an offset). The railing stays drawn.
## Round 10x: Baravika's forest from photographs

The forest in Baravika was still flat coloured stripes. Now the trunks either
side of the path are real pine and birch bark (four variants, a new one each
time a slot comes round, so the walk does not repeat), the thin trunks in front
of the photographed pine wall are the same bark hazed into the dusk, and the
ground is a photographed moss carpet with drifts of pine needles, laid in
perspective row by row from a few prebuilt scales so it moves with the walk.
Photographed ferns and the odd mossy stump stand along the path edges, under
the mushrooms. The cassette tape is now a digitized photo too. Positions follow
the same formulas as the drawn forest, so the parallax and the fly-agaric sway
are unchanged; every picture is built once and cached, and a frame costs no
more than the stripes did. Made by `tools/digitize_forest.py`, credited in
CREDITS.md.
## Round 10x: Goda sardze's square is made of photographs

The square in front of the monument was flat drawn shapes. Now it is built from
digitized photos (Open Images, CC BY 2.0, `tools/digitize_sardze.py`), each
shrunk to one pixel per lo unit and reduced to a few palette tones with an
ordered dither: three lindens keyed out of photos of lone trees against the sky
(alternately mirrored along the boulevard, in the game's verdigris greens), the
shaft and plinth faced with real ashlar courses (a honed band keeps the drawn
inscription readable), red granite steps from a photo of pink granite, cobbles
from a cobbled street, and heaps of carnations at the foot. The child's balloon
and the tourist's camera are photo sprites too. The square is composed once into
one cached layer; the guard, officer, tourists and watchers stay drawn.
## Round 10f: Tirgus cirtiens' market is photographed

The blocky scenery behind and in front of the stall is now digitized from real
photos (Open Images, CC BY 2.0), made by the new `tools/digitize_market.py`. The
pavilions keep their generic arched-gable shape but are faced with a photographed
block wall and window band, a half-moon lunette of glass blocks and a corrugated
roof edge; the sky behind them stays clear for the drifting clouds. The counter is
weathered boards in staggered lengths, under a carmine and plaster valance that
takes its folds and scalloped hem from an awning photo; the floor is a hall's
concrete. The painted foot marks are gone (the kick was removed). The scale is a
digitized kitchen scale on the sprite layer; its needle still quivers on the dial.
All layers are loaded once and blitted; the shoppers and the tante stay drawn.
## Round 10x: Lāstekas in front of a photographed house

The flat drawn wall is now a real house front: a palace photographed square on
under a grey sky, digitized to 320 x 148 lo pixels and graded to plaster greys
(and to warm amber when the sun comes out), with a few windows lit by lamplight.
The icicles are cut from photos of real icicles, each straightened into the
cone the game always drew; the game shows the bottom `len` of a 34-unit sprite,
so the tip pixel sits exactly where the rules put the tip. They shine gold in
the sun from their own sprites. The snow heap is a lump of photographed snow and
the hats stacked on the player's head are a photographed knitted beanie in two
colours. The roof edge, gutter, tape, caretaker and the player stay drawn.
All scaled layers are made once and kept. `tools/digitize_lastekas.py` remakes
the assets.
## Round 10e: Uz kortočkām's street is photographed

The last drawn blocks of scenery behind the squat are now digitized photographs,
graded to the game's dusk (`tools/digitize_kortockam.py`): the panel block on the
left is a real tiled block with loggias (a lit copy of it supplies the flats whose
lights come on, so the windows still switch on and off), the three market pavilions
are weathered painted sheet metal with glazed iron fans in their arched windows
(the dairy hall's lit amber), the passing tram is a photographed side-on tram cut
out and repainted in the game's blue with its saloon lit, and the street is real
cobbles with the rails in them. The PIENS neon, the ledges the pigeons sit on and
the doors stay drawn. Everything is built once and blitted; the block is only
recomposed when a light changes.
## Round 10x: Pēdējais tramvajs walks a photographed street

The night street behind the hare is now digitized photographs instead of flat
blocks (`tools/digitize_tramvajs.py`). The far skyline is a real roofline with a
spire, a chimney and a tower, cut out of its sky and sunk into the night. The
apartment blocks are five photographed façades (a 1929 Siemensstadt block, Le
Corbusier's Unité, a panel block, a school, a yard at night) turned to night
blues, their glass lit amber pane by pane; the window flicker in `ambient.py` now
finds those panes in the photo and switches a handful at a time. The kiosk is a
real green wooden booth with its glazing lit; the pavement is wet granite setts.
The crate, the heap of stones and the moose (now a real one crossing a road, its
legs long enough for the hare to duck under) are photo sprites too. The lamp posts,
rails and tram wire stay drawn lines, and the tram itself stays drawn: its windows
hold the swaying passengers and the conductor at fixed places.

## Round 9: the scenes make their own noises

Between the music and the hits, each game's scene now makes a quiet far-off sound
every 4 to 9 seconds: a cuckoo and a woodpecker in the forest, gulls and plips at
the canal, meltwater drips under the icicles, a dog and a distant tram bell at
night, chatter at the market. New built-ins `chirp`, `cuckoo`, `woodpecker`,
`gull`, `plip`, `drip`, `dog`; per game in `sound.AMBIENCE`, or `ambience = [...]`
in `game.toml`. They use their own random numbers, so seeded rounds are unchanged.

## Round 8: Mikriņš gets its feel pass

The new minibus game gets the same treatment as the others. The bus rattles on
the cobbles, jumps on a pothole with dust and splashes, throws sparks and bits on a
crash (with a short hit-stop), puffs exhaust (faster in a green wave, when the
kerbs also streak by), flashes its indicator on the side it turns to and lights its
brake lights while stunned. A pickup rings the door chime and lights the door; a
near miss gets a honk from the other driver (new built-in `honk`). The sky gets a
low sun, a paler horizon and the shared photographed clouds, and close houses get
doors and chimneys.

## Round 7c: full screen by default, on the external display, fast

The engine now starts in full screen (`--windowed` for a window). With an
external monitor plugged in it opens on the biggest display; `--display N`
chooses another. On any display larger than 1280x720 it draws at 1280x720,
which is the sprites' own density, and the graphics card enlarges the picture
to the screen. Before, a 1080p-sized display was drawn at full size on the
processor: 7.6-8.2 ms a frame here against 3.6-4.2 ms now, which leaves the
camera's pose model the rest.

## Round 7b: the square and the roofs make their own noises

Four new built-in sounds: `coo`, `shutter`, `chatter` and `giggle`. In Goda
sardze the pigeon that lands on the cap coos, the tourist's camera clicks,
tourists babble and the child with the balloon giggles, instead of reusing
blips and jumps. In Jumta balodis the pigeon coos at each new district and
the cat meows when it is the one that got you.

## Round 7: Goda sardze gets the same finish as the rest

The guard and the bystanders were the last people drawn without an ink
outline or a face. The guard now has the outline, two eyes that blink, a
shadowed cap peak and polished boots; the bystanders get an outline and dot
eyes. The square gains a paler sky toward the roofs, slow photographed clouds
(the shared `makoni.png`) and carnations laid at the foot of the monument.

## Round 6c: Dīvāns joins in

Dīvāns now draws the player with the dressed figure too, and the cat lets out
a short synthesized meow (new built-in `meow`) when it slides off the sofa.

## Round 6b: HUD lines that read over any backdrop

`g.text(..., plate=colour)` fills a small plate behind a line of text on the
lo layer. Kanāla pīles (time and record over the house row) and Rīta rosme
(score and record over the panel house) use it, matching the dark top bars
Baravika and Uz kortočkām already have.

## Round 6: the player gets dressed

The games that show the player's own body (Lāstekas, Rīta rosme, Paraugs)
drew it as a flat mustard silhouette, the one thing on screen that looked
unfinished next to the drawn tante, omīte and conductor. `g.figure(inp,
style="dressed")` (new `engine/rbg/costume.py`) draws the same mirrored
joints as a chunky 8-bit person: a tracksuit jacket in the player's colour
with white stripes down the sleeves and trousers, a knitted cap with a bobble,
a face that blinks, shoes and a shadow. It is drawn at lo resolution in a small
box around the body and scaled with hard pixels, so it matches the other
characters and costs about as much as the flat figure. The flat style stays
the default (the see-through people in the menus use it).

## Round 5b: one baking path, and Rīta rosme

- Two threads had each moved music making out of the game's process. Now
  there is one path: the baker in `Sound`. Without a data folder it bakes
  into the system temp folder. Without an audio device it makes nothing ahead
  and makes each sound the first time it is needed.
- Rīta rosme: each repetition climbs the combo scale from the bottom of each
  new exercise, so a set sounds like counting up, with a small dust puff at
  the feet. Reaching the norm gets a clap. The free programme speeds up the
  music. The radio plays the `march` mood.

## Round 5: frame rate back (webcam regression)

The webcam's frame rate dropped after the polish rounds. Profiling a round at
1080p and 1440p showed three costs, worst first:

- **Sound synthesis in the game's process.** Built-in sounds were made on
  first use and music loops in threads, all plain Python holding the
  interpreter lock for seconds: frames, and the pose model sharing the
  process, waited. Now `Sound` bakes everything (every built-in, combo
  notes, jingles, every game's loop and its hurry loop) in a separate
  process into `data/cache/sound/<version>/` and the game only loads wav
  files. Pitch variants are a cheap resample of the baked sound. The first
  start bakes in about 5 seconds behind the attract screen; later starts load
  in a tenth of a second. With dummy audio (tests) or no cache folder it falls
  back to making sounds itself, as before.
- **The CRT overlay** was a full-screen per-pixel-alpha blit, 3.5 ms at
  1440p. Now the scanlines are multiply-fills over a quarter of the rows and
  the vignette is four thin edge strips: 0.2 ms at 720p, 0.7 ms at 1080p.
- **Screen flash** allocated a full-resolution alpha surface every frame
  (4.5 ms at 1440p). It now tints the 320x180 world layer with one kept
  surface; sprites stay crisp on top of the flash.

Whole step at 1080p, keyboard puppet, sound muted to isolate drawing:
4.8 to 10.4 ms depending on the game (Tirgus cirtiens is the heaviest, from
its many large HD sprites).

## Round 4: characters that move (Baravika, Kanāla pīles, Pēdējais tramvajs)

The people and the things you touch now breathe, wind up, follow through and
react. All of it is drawn at draw time from the rules' public state (the rules
are untouched), from each game's own `random.Random` (never `ctx.rng`), and
the same seeded keyboard-puppet round ends with the same score and the same
rules state, seed for seed. Each game has a small `anim.py` (non-uniform
squash and stretch with a size cache, a tilt about the sprite's anchor,
blinks, one-shot clocks, and `breathe`, `land`, `recoil`, `wobble`, `pop_in`
built on `rbg.juice`). A frame costs about 0.1 to 0.7 ms more at 1280x720.

- **Baravika**: omīte breathes, blinks (a new drawn frame) and waddles in with
  a forward lean. When she gets your mushroom she hops with glee and walks off
  grinning (a second new frame); when you beat her to it she huffs and shakes
  her head. On the end card she pops in and gives her line a little hop.
  Mushrooms sprout with an overshoot instead of a linear grow, the one in
  reach bobs eagerly, and the giant strains taller while you pull it. Picked
  mushrooms fly into the basket on an arc instead of vanishing; a fly agaric
  puffs and is gone, a wormy one is flung aside, a find is held up. The
  basket slides after a lane change and swings behind the step, dips and
  springs on every catch, and shakes when a fly agaric empties it. The moose
  plods in with a bob, plants its feet and breathes.
- **Kanāla pīles**: every duck rocks fore and aft and sits deeper on the
  down-beat, each on its own phase; a fleeing duck flattens out, a clap makes
  ducks jump in surprise, a touched swan puffs up and shakes, and anything new
  on the water (a duck escaping from the basket) pops in. The grandmother pops
  up behind the railing, leans back, throws and ducks away again. Caught
  ducks drop into the basket on an arc; the basket dips on a catch and
  wobbles when one climbs out. The fist snaps shut on a lunge, jerks back up
  with a duck and shakes off a rubber duck or a loaf. The fine card slaps in
  and fades. The judge duck settles in, breathes, blinks (a new frame), nods
  at each line of the verdict and shakes its head at a zero.
- **Pēdējais tramvajs**: the hare stretches with its speed in the air (as
  well as the old take-off stretch and landing squash), squashes as it ducks,
  leans into the sprint, gives a proud pump after a clean dodge, jumps out of
  its skin at a near miss and reels on a stumble. The tram rocks on the rail
  joints. Its passengers are now separate silhouettes (bare head, hat,
  headscarf) clipped to the windows, swaying on their own phases, lurching
  forward when the tram brakes and bouncing when the hare gets on. The
  conductor blinks and grins whenever the hare comes to grief (two new face
  frames over the tram). Hanging signs and washing sway from their top and
  swing hard when hit, crates shudder, the market bag waddles, the gull bobs,
  the moose plods, the overtaking granny trots, taken talons spin off and
  fade, and talons thrown by the crowd pop in.

New frames come from each game's make_assets.py (`omite_mirkst`,
`omite_prieks`; `tiesnesis_mirkst`; `konduktors_mirkst`, `konduktors_smaids`,
`pasazieris1..3` and a tram without baked-in passengers). `--frames` writes
only these, already digitized onto the grid `tools/digitize_games.py` gives
drawn sprites, so no photos are needed; the full make_assets + digitize pass
still reproduces every other sprite byte for byte. 0.4 to 7 KB each.

## Round 4: characters that move (Tirgus cirtiens, Jumta balodis, Uz kortočkām)

The people and animals stopped being cut-outs. They breathe, blink and fidget
while nothing happens, gather themselves before they act, and answer the
player for half a second after a hit or a miss. Most of it is draw-time
transforms (a 1 to 3 % breathing scale, a squash or stretch, a tilt), plus a
few extra frames drawn by each game's make_assets.py (0.5 to 2.9 KB each).
Things that used to pop in or out in one frame now scale in with
`ease_out_back` or punch with `punch` from `rbg.juice`. All of it is drawing
only, from each game's own `random.Random`, never `ctx.rng`: seeded bot
rounds give the same scores as before, and frames cost the same within noise.

- **Tirgus cirtiens.** The tante has five new 8-bit frames: a blink, a
  wind-up (arm cocked low, eyes narrowed), a talking mouth (she no longer
  flings her arm up just to speak), a clap with a broad smile and a scolding
  finger. She breathes and shifts her weight, crouches into the wind-up in the
  last 0.28 s before each throw and springs tall into the throw. She claps on
  a streak of three, a bonus or a finished dish, and wags her finger at a drop
  or a struck kettlebell. Flying goods stretch along their path when fast and
  go round at the top of the arc, a hopping potato squashes where it lands, cut
  halves burst apart a touch bigger before they tumble, the cut's star snaps
  open and hearts swell in. Her speech bubble grows out of its tail and shrinks
  away, and an emptied crate in the HUD jumps when a life goes.
- **Jumta balodis.** The pigeon squashes short and tall on a strong flap,
  stretches long in a dive and breathes while it hovers at the start (its hat
  goes with it). The cat on the chimney breathes, blinks and tilts its head,
  swipes as the pigeon passes, then turns its back and sulks; if it was the
  cat that stopped the pigeon it closes its eyes smugly and bounces. The
  chimney sweep breathes, blinks, leans on his brush, and lifts his top hat
  with a grin when the pigeon takes his luck. The carpet granny bobs as she
  shakes and, when the pigeon flies into her dust, drops the carpet's corner
  and shakes her fist. Seeds shrink into the beak instead of vanishing, and a
  hit Zhiguli squats on its springs. New frames: `kakis_mirkt`,
  `slaukis_mirkt`, `slaukis_sveic`, `vecmamina_dusmas` (listed in
  `tools/digitize_games.py` so they get the same pixel grid).
- **Uz kortočkām.** The squatter breathes, blinks, glances round the market
  and looks toward the tram or the babushka coming. He chews after each seed,
  grins at a tram survived, a polite greeting, pigeons shooed or a gift, and
  flinches with screwed-up eyes when a stripe goes. After about ten seconds
  under the line without a rest his legs start to tremble, harder the longer
  he holds, with sweat dropping off his brow; the babushka's rest calms them.
  Leaning, the far arm swings out for balance. The babushka waddles, blinks,
  frowns and shakes her head while you stay squatting in front of her, and
  nods twice, beaming, when you stand up for her (new faces `babushka_mirkt`,
  `babushka_prieks`, `babushka_dusmas`). Bag pigeons glide in one after
  another and fly off when shooed instead of vanishing, the tracksuit copycat
  pops in at stage 2 and its legs shake with yours, and the flag on the shell
  pile springs up and flutters.

## Round 3: living backdrops (Baravika, Kanāla pīles, Pēdējais tramvajs)

A still backdrop makes a busy screen feel like a menu. Each of these three
games now has a few slow, small things moving behind the play. They sit on
the lo layer under every sprite (or are small hd sprites drawn before the
round's own), never cross a lane, and draw from their own `random.Random`,
never `ctx.rng`. Bot rounds give the same scores as before, seed for seed.
Each game keeps this in its own `ambient.py`, which `game.py` ticks in
`update` and draws between the backdrop layers. Drawing costs 0.1 to 0.3 ms
more per frame at 1280x720, and a whole frame stays near 5 ms.

- **Baravika**: the far forest wall is now a digitized photo of a real pine
  wood, hazed toward the forest's night blue so it stays behind the drawn
  trunks. Pine boughs hang from the top edge and sway, three slanted light
  shafts slowly brighten and fade with dust motes in them, pine needles and
  the odd leaf tumble down, and a red squirrel (also from a photo) bounds
  along the far forest floor every half minute, stopping once to look at you.
- **Kanāla pīles**: the backdrop's sky is cut out once so clouds drift behind
  the far houses, with a dusk glow over the roofs. Windows go on and off, one
  flickers blue with a TV, the water glints (warmer under the far wall, where
  the windows reflect), a cyclist or a walker passes behind the railing, and a
  gull (digitized photo) stands on the far wall, turns, takes off over the
  roofs and later lands somewhere else. Another one glides past high now and then.
- **Pēdējais tramvajs**: stars twinkle in the far layer. In the house layer
  windows go on and off, both street lamps throw a cone of light and one of
  them buzzes and stutters, and now and then a boxy car with headlights drives
  the far lane behind the tracks. Each round also picks its weather: drizzle
  with rain rings on the near pavement, light snow or a clear night. Nothing
  lands where you run, so nothing looks like a puddle you have to jump.
  Everything moves with the layer it belongs to, so the parallax stays right.

The photo pieces come from `tools/digitize_scenery.py` (Open Images, CC BY
2.0, in CREDITS.md) and are 0.5 to 13 KB each.

## Round 3: backdrops that live (Tirgus cirtiens, Jumta balodis, Uz kortočkām)

The play stayed the same; the world behind it now moves a little, so a round
feels like an afternoon in Riga rather than a still picture. Every touch is
quiet (faded colours, small, slow) and sits behind the play, draws from its
own `random.Random` (never `ctx.rng`), so seeded rounds are identical, and
costs about 0.1 to 0.2 ms a frame.

- **One photographed sky for three games.** `tools/digitize_games.py --scenery`
  cuts the clouds out of an Open Images photo (`ps.sky_layer`: only the
  clouds kept, a few palette tones by brightness, ordered dither, edges
  cross-faded so the strip tiles) into `makoni.png` for each game. The games
  drift it sideways; the sky between clouds is whatever the game paints, so
  the same picture works as an overcast market sky, a blue rooftop sky and a
  dusk street sky. Credited in CREDITS.md.
- **Tirgus cirtiens.** The painted sky and clouds are cut out of `fons.png` at
  start and replaced by an overcast sky with drifting photo clouds behind the
  pavilions. Shoppers in hats, headscarves and fur caps, faded into the hall,
  walk past behind the counter with string bags. Steam rises from a soup pot
  at the right end. The scale's needle quivers and jolts each time tante throws.
- **Jumta balodis.** Clouds at two speeds: the photo clouds far and thin
  (drawn at low alpha so the HUD and gulls stay readable), the drawn ones
  nearer and faster. The sky colour now eases over a few seconds into a new
  district instead of switching in one frame. Distant roofs gained TV aerials
  and lit chimneys whose smoke leans with a gusty wind.
- **Uz kortočkām.** Dusk clouds drift over the panel block and the pavilions.
  Passers-by walk along the far pavement. Pigeons sit and peck on the
  pavilion ledges and the block's roof, scatter when a tram comes and drift
  back. A red PIENS neon on the dairy hall buzzes and stutters out, and lights
  in the block go on and off.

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

## Round 4a: music that takes longer to repeat, and a crowd that cheers

- **A and B sections.** The loops were 8 bars, so they came round every 12 to
  19 seconds; in a 90-second round you heard the same tune six times. Each
  loop is now 16 bars: the A section as before, then a B section that moves
  up a fourth, sings in longer notes and busies the hats, and turns home
  through the A cadence. 25 to 40 seconds before a repeat.
- **Made at start-up.** All games' loops are written in a background thread
  while the attract screen idles, so the first round never stutters while
  its music is made.
- **Crowd cheer.** When the people watching start to cheer, the engine plays a
  short synthesised `cheer` and drops a little confetti, whatever the game
  does with the cheer itself. New built-ins `cheer` and `clap`.

## Round 4b: Goda sardze gets a march

- New music mood `march` (major, 104 bpm, oom-pah bass, snare on the
  off-beats with a little roll) for the changing of the guard.
- Feel pass in its adapter: a ring as the pose clicks into place, holds kept
  in a row climb the combo scale, KĀ AKMENS knocks grey chips and dust off
  the guard with a low thud, breaking a hold ends the chain with a hurt sound.
  No hit-stop added: this is the game about standing still.

## Round 4c: Lāstekas

- New music mood `frost` (mixolydian, 128 bpm, thin 12.5% pulse lead): bright
  and a little nervous. New built-in `tink`, a glassy ice sound.
- Snapped icicles tink and climb the combo scale with the clean streak, so a
  run of five you hear building before the X2 lands. The thaw flashes amber,
  shakes and speeds the music up for the last ten seconds.
