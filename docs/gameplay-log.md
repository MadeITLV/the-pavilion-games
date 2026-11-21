# Gameplay log

A running record of gameplay ideas for the Pavilion games: what was researched,
what was built, what was left out and why. Newest round first. It covers rules,
mechanics, modes and balance. Engine, menus, visuals and sound have their own threads.

## What the research says (2026-11-21)

Sources: Lavski's two Kinect design write-ups (Mini Ninjas Adventures) and Alan Jack's
motion-control rules on Game Developer, AllofUs on multi-person public interactives,
and Müller et al., "Looking Glass" (CHI 2012, a field study of a camera game in shop windows).

| Finding | What it means here |
| --- | --- |
| Public sessions are short: 31 s on average, a long tail of minutes. People leave from time pressure, not boredom | A round must be worth it in its first 30 seconds and end on a high point, not fade out |
| Almost nobody plays alone in public; groups of 2 to 5 do, and spectators copy what they watch | Rules must be readable from behind the player. Goals belong on the screen, not in the player's head |
| Big, open, stretched movements feel powerful; small or folded ones feel weak and get lost in tracking noise | Reward the big version of a move, never require a small precise one |
| A swipe tires after a dozen repeats, a held arm sooner. Use short bursts with rests | Keep rounds near a minute, alternate body parts, build rests into the rules |
| Players drift from the taught gesture and invent their own | Wide timing windows and forgiving first mistakes |
| Short self-contained rounds let people join and leave | No game should need more than one round to make sense |
| Collaboration should scale quietly with the number of players | Kept for the two-player work, once the engine runs two players |

## Round 21: no round ends by the clock

R: games should run until the player fails and get harder with time. Every game kept
its minute as a milestone that pays, and then goes on, harder. Nothing ends a round
now except failing.

| Game | The milestone, every time round | What gets harder | What ends it |
| --- | --- | --- | --- |
| Tirgus cirtiens | a market day of 60 s, closing sale | more goods at once, shorter gaps, more kettlebells | the crates |
| Pēdējais tramvajs | a depot every 4 stops | speed up to 230, no carrot back at stops, talons for a carrot double | the carrots |
| Jumta balodis | the rooster at 540 m (once) | speed, narrower gaps | a hit without hat or luck |
| Kanāla pīles | an hour of 60 s with a norm (12, then +14 an hour) | everything swims 20% faster an hour | a norm not met |
| Baravika | a day of 60 s with a norm (6, then +6 a day) | the forest goes by 18% faster a day | a norm not met |
| Uz kortočkām | the market closes every 90 s | less time between events | the stripes |
| Goda sardze | a watch of 8 posts | longer holds, less time to take a pose, a stricter limit on moving | the stars |
| Lāstekas | a winter of 60 s, thaw, spring | faster and more icicles | the hats |
| Rīta rosme | a programme of 7 exercises and the free one | norms 40% higher each programme | three remarks (under half a norm) |
| Dīvāns | a house of 5 floors | faster, deeper obstacles, closer together | the cushions |
| Mikriņš | the last stop every 60 s | speed, denser traffic | the hubcaps |

Three games had no way to fail and got one. Pīles and Baravika got a norm that rises,
shown under the clock, because both are about gathering. Rīta rosme got remarks from
the radio, three and you are sent home; the first exercise of the morning is forgiven.

Median round by bot (beginner / average / master), seconds: Tirgus 26 / 43 / 106,
Tramvajs 80 / 208 / over 600, Pīles 180 / 240 / 300, Baravika 120 / 180 / 240,
Sardze 100 / 161 / over 600, Lāstekas 43 / 71 / 145, Rosme 90 / 238 / 397, Dīvāns
60 / 158 / 556, Mikriņš 76 / 181 / 279. The masters are bots that never tire and
never misjudge, so "over 600" is a ceiling no person reaches; the numbers to watch are
the first two columns. Tirgus is the short one for a beginner (the first 20 seconds
cost nothing now, up from 14).

Also here: the snow heap in Lāstekas is 46 wide (was 70), so one step or a lean gets a
head out from under it in a small room. Rīta rosme no longer sets `min_rise` for the
jump and takes the engine's new default.

## Round 20: what R found while playing

- **Salute (Goda sardze).** The engine gives the wrist, and at a salute the wrist is a
  hand's length from the face. The level came out around 0.55 against a bar of 0.7.
  The binding now gives full level out to 0.4 of an arm from the mouth.
- **Tirgus cirtiens** drew one streak through the fast positions of both hands, so a
  line ran from hand to hand. Each hand has its own streak now.
- **Kanāla pīles.** A grab needed the engine's gesture exactly (a dive that stops, or a
  thrust). Now a hand that lands on a duck while still moving has caught it. It can
  only fire on a duck, so it adds no misses.
- **No forced ends.** R: games may go on forever. The rooster in Jumta balodis is a
  milestone again (bonus once, the flight goes on) and not the end of the round.

## Round 19: Jumta balodis gets soft wires and an ending

The bots pointed at it: every master flight ended in the wires (16 of 16). A full flap
lifts 58 units and the late gaps are 54 high, and a camera reads the size of a flap
roughly. Too high was both the easiest mistake and a deadly one.

**The wires are soft.** Flying into them throws the pigeon back down and shakes two
seeds out. They never take the hat and never end a flight. What ends a flight is what
looks hard: chimneys, lamp posts, roofs, the cat, a gull meeting an empty pigeon.

**The rooster is reached.** (Changed in round 20: it pays once and the flight goes on.) It used to be "always ahead, never reached", and with soft
wires a good player would have flown for ten minutes with a queue behind them. Now it
stands 540 m out, at the end of the third district. Arriving ends the round (about 78
seconds) with 150 points, 50 more with the hat on. The top rank, GAIĻA DRAUGS, is for
getting there. Bots: beginners get there one time in eight, average players nearly
always, and the score still spreads them (900 to 1300).

## Round 18: Mikriņš, the far kerb

The bots showed the problem: a beginner made 912, a master 995. The best line was
"park at the right kerb", and once you were there the street had nothing more to ask.

**People across the street.** A driver with two pickups in a row starts seeing people
at the left kerb, beyond the tram rails. They pay 20 more a head. Getting there means
crossing every lane and coming back for the next stop, so the whole street is in play
and the one move (the wheel) has more to do. Never two far stops running, never a tram
alongside them, and one miss sends them away until the next two in a row: the game
gets wider only for somebody who is ready. Bots now: 780 / 960 / 1040, with the top
tenth of masters at 1265 against 1140 before. The first time, the screen says VIŅPUS
IELAS MAKSĀ VAIRĀK!

Checked in a closed loop through the webcam noise profile with a quarter second of
reaction time: no more crashes than before the change.

**Goda sardze** draws the guard's shins itself when the camera sees no ankles.

## Round 17: one player, and nothing below the knees

The room is small: the camera sees a player down to the knees and no further, and
one player at a time is what the room has space for.

**One player everywhere.** Every game's `players` is `[1]` now, Rīta rosme and Dīvāns
included (the sofa is carried by one person, an end in each hand). The two-player code
in the rules stays, tested and unused, for a bigger room.

**No feet.** The engine reads kick, one leg, run, jump and squat from knees and hips.
Game side: Tirgus cirtiens has no kick any more, the goods that used to roll along the
floor now roll at knee height and are chopped with a low hand (one verb, two heights).
The giant baravika is pulled with a deep squat instead of hands at the ground. The
"stork" pose in Goda sardze and Rīta rosme asks for a lifted knee in words too.

## Round 16: Pēdējais tramvajs forgives what the camera sees late

Played Tramvajs through the webcam noise with a bot that presses jump at the perfect
moment, and one that presses 0.15 s early.

- Finding: the jump window was about 0.15 s either side of perfect. On the clean
  picture the perfect bot reached the depot 7 times in 8 and the early one never. On the
  webcam picture it was the other way round: perfect timing tripped on every obstacle,
  because the camera sees a jump about 0.15 s after it starts.
- Change: the hare may be inside an obstacle for 0.14 s (`LATE`) before it trips, and
  time on the way up does not count. The same grace covers a squat under a hanging thing.
- After: both bots reach the depot 8 times in 8 on both pictures.
- Jumta balodis could not be checked this way: the keyboard stand-in flaps too slowly to
  fly it, even on a clean picture. It needs a person at a camera.

## Round 15: Mikriņš retuned against a noisy webcam picture

Played Mikriņš through the engine's webcam noise (`NoisySource`, 90 ms late, jitter,
dropped frames) with a driver that also reacts a quarter of a second late, like a person.

- Finding: with the wheel setting how fast the minibus moves sideways, the late picture
  made the driver weave and crash 3 to 5 times a shift.
- Change: the wheel now sets where the minibus is. Straight is the middle of the street,
  turned right is the kerb, and it stays there while held (`REACH` 1.3, `FOLLOW` 8).
- Also: the crash box is narrower than the drawn minibus (`BUS_HIT` 0.115 against 0.15),
  the street is a little slower, people get in from 0.55 out (was 0.62), and the gap
  kept clear around people at the kerb is longer.
- After: the same late driver on the noisy picture finishes 4 or 5 shifts in 6 with 1 to
  4 crashes while the dial pushes the speed up. Rules-only bots: first-timer 60 s / 890,
  middling 920, master 940.
- Not checkable here: Dīvāns in a closed loop, because the keyboard stand-in cannot hold
  a hand at a chosen height. Its ends ease toward the hands (`EASE` 14), which takes the
  jitter out.

## Round 14: Mikriņš, the first steering game

Research note: holding an imaginary wheel is the gesture people try at a camera without
being told, and the engine's `steer` move had no game. It is read from the angle between
the two hands in the flat picture, so it suits the webcam.

- New game `games/mikrins/`: drive a route minibus down a cobbled Riga street, seen from
  behind. One control, the wheel in the air.
- People wave at the right kerb and jump in if the minibus passes along it. Pickups in a
  row pay more. Potholes shake a passenger out, cars and trams cost one of three hubcaps.
- Fairness is built into the street: close traffic never takes more than two of four
  lanes, and nothing is at the kerb just when people are.
- After 60 s the last stop pays for passengers aboard and hubcaps left.
- A cheer from the people watching is a green wave: traffic pulls over for 4 s.
- Bot table at first (dial at 0.4): first-timer 38 s / 190, middling 60 s / 1025, master
  60 s / 985. Retuned in round 15. A driver who never touches the wheel lasts a median
  of 30 s or more. Ranks at
  200/500/800/1050.
- To check on a real camera: `full` (35 degrees of wheel for full lock) and `TURN` (1.25
  street widths a second), and whether first-timers find the kerb without being told.

## Round 13: a freeze moment, shouting neighbours, webcam check

- Rīta rosme: once a round, in the middle of a lively exercise, the radio crackles and
  the music cuts out: STOP! Whoever stands still for 2.6 s (after 0.7 s to notice) gets
  40 points for discipline, then the exercise carries on where it stopped. It is the
  freeze-dance moment that makes a group laugh. The round is now 67 s.
- Dīvāns: a bump that costs a cushion gets a line from a neighbour (KLUSĀK TUR!, MAN
  BĒRNS GUĻ!). The players now wear the engine's dressed figures.
- Webcam check of timing in all games: every game reads either levels (squat, lean,
  poses, hand positions) or free-timed fires, and Tramvajs already forgives a late jump.
  Nothing needs a frame-exact move. The engine's webcam table says quick moves lose 2 to
  5% of fires, which the Rīta rosme norms absorb (the dial lowers them after a weak set).

## Round 12: Dīvāns, a game two people play together

Research note: in every two-player game so far the players stand side by side and keep
their own score. What makes strangers laugh at an exhibit is having to coordinate on one
object (the "pivot!" problem of carrying furniture). It also suits a webcam: only the
height of the hands in the picture matters.

- New game `games/divans/`: carry a sofa up five floors of a stairwell. The two ends are
  as high as the hands. One player holds both ends, two players hold one each.
- Things hang from the ceiling and stand on the floor and drift past. The whole sofa has
  to clear them, right end first. Pairs of a high and a low thing force a tilt.
- A cat rides the sofa and slides when it tilts. Floors reached with the cat on pay extra.
- Three cushions are the lives. The first two things cost nothing. A cheer from the
  people watching brings a cushion back.
- Bot table (dial at 0.4): first-timer 60 s / 680, middling 60 s / 960, master 60 s / 990.
  Six first-timers in ten get the sofa home. Ranks at 300/600/800/950.
- To check with real people: whether hands at rest (hanging) and hands overhead cover the
  range comfortably, the cat's patience (`CAT_HOLD` 0.22), and whether two strangers
  manage the pairs.

## Round 11: every move plays on a plain webcam

The webcam is now the main input and the depth camera is paused. An audit of all ten
games found one move that needed depth: the lunge that grabs in Kanāla pīles.

- The engine's `lunge` now also fires on a hand brought down fast that then stops, like
  a hand going into the water. It is read from the flat picture, so any webcam sees it.
  The thrust toward the camera still works where there is depth.
- Not a grab: a sideways sweep, a slow hand, both arms flapping down, an arm dropped to
  the side, a tracker jump.
- The practice screen and its demonstration figure now show the downward grab, and the
  prompt reads CEL ROKU UN ĀTRI GRĀB LEJĀ!
- The other moves (kick included) only compare positions in the picture and were fine.
- To check on a real webcam: `down_speed` (2.0 arm lengths per second) and `down_drop`
  (0.25) in `controls.toml`, and whether moving between ducks ever grabs by accident.

## Round 10: Rīta rosme, a game for a whole group

Research note: the exhibits people queue for are the ones a group can do at once with no
explanation (radio gymnastics, "Simon says", fitness-game warm-ups). Until now every game
asked for one or two moves, and nothing used all of them.

- New game `games/rita-rosme/`: a radio on a windowsill calls morning exercises in a
  panel-house courtyard. Seven exercises of 6 s each (warm-up, hard and gentle in turn,
  one rest), then a 7 s free programme where anything counts. 64 s, never ends early.
- It uses ten moves: hands up, clap, lean, jump, squat, run, kick, flap, one leg, still.
  The notice board shows a stick figure doing the one that is called.
- A repetition pays 10, the norm pays 30 more. The norm follows the difficulty dial.
- The people watching are the courtyard: their energy brings neighbours to the windows
  and multiplies every repetition up to double.
- One or two players, each with their own count.
- Bot table (no crowd): first-timer 330, middling 628, master 968. Ranks at 300/600/900/1200,
  so the top rank needs the courtyard to join in.
- To check on a real camera: whether each move's detector fires once per repetition at a
  natural pace (squat and hands-up are counted on the way in), and the crowd energy scale.

## Round 9: bots over all eight games, and four fixes from their numbers

`uv run tools/balance.py -n 100` after this round (median round length in seconds and median score):

| Game | First-timer | Middling | Master | Ends |
|---|---|---|---|---|
| Tirgus cirtiens | 27 s, 712 | 51 s, 2982 | 60 s, 6832 | 60 s or five drops |
| Pēdējais tramvajs | 46 s, 746 | 107 s, 3284 | 110 s, 4192 | the depot at stop 4, or the tram leaves |
| Jumta balodis | 28 s, 304 | 66 s, 802 | 50 s, 556 (crude bot) | a crash |
| Kanāla pīles | 60 s, 34 | 60 s, 59 | 60 s, 80 | 60 s |
| Baravika | 75 s, 100 | 75 s, 163 | 73 s, 191 | 75 s or a full basket |
| Uz kortočkām | 43 s, 1004 | 70 s, 3958 | 90 s, 11610 | closing time at 90 s, or four stripes lost |
| Goda sardze | 54 s, 1645 | 52 s, 2947 | 50 s, 3031 | eight posts or three stars lost |
| Lāstekas | 39 s, 140 | 53 s, 462 | 60 s, 1032 | spring at 60 s, or three hats lost |

What the numbers showed, and what changed:

- **Uz kortočkām had no end.** A master held the squat for over two minutes (126 s median)
  while a queue waits and legs burn. Now the market closes at 90 s: TIRGUS SLĒDZAS! TU IZTURĒJI!,
  150 points for every stripe left, and the top rank is reaching closing time. Rules version 3.
- **Jumta balodis: gulls were the top killer at every level,** often inside a gate where there
  is no room to dodge. Gulls now only come when they will meet the pigeon in open sky, and a
  gull that reaches a pigeon with seeds in it steals up to three seeds and leaves instead of
  ending the flight ("gulls want the bread"). Only an empty pigeon gets the beak. First-timers
  went from 22 s to 28 s, middling players from 49 s to 66 s.
- **Baravika was the longest fixed round** at 90 s. Now 75 s, with the moose and the giant
  bolete moved earlier to fit. Rules version 3.
- **Goda sardze's top rank was out of reach** (3100 points, a perfect bot makes 3039). Now 2900.

Still open: Pēdējais tramvajs runs 110 s for a good player. It has rests at every stop, so
it may be fine, but it is the longest round in the set.

## Round 8: the six older games tell the engine how the player is doing

The engine's dial (`ctx.flow`) and the onboarding help box both need games to report
successes and failures. Until now only Goda sardze and the example did.

- All six older games now call `flow.hit()` and `flow.miss()` from their adapters
  (`_tell_flow`): a cut and a drop, a cleared obstacle and a stumble, a seed and a lost hat,
  a caught duck and a splash or a fake, a picked mushroom and a fly agaric, a cracked seed
  and a lost stripe. Three misses in a row bring up the corner box that shows the move again.
- Two games also read the dial, the two where bots showed first-timers lasting the shortest:
  Tirgus cirtiens (a beginner gets 10% more time between throws, a regular up to 25% less)
  and Jumta balodis (a beginner gets up to 14 px more room in every gate). Rules version 3 each.
- Pēdējais tramvajs remembers a jump for 0.15 s, so one made a moment before landing still
  counts. The engine research found the body and camera lag about a tenth of a second.

## Round 7: a ninth game, Lāstekas, played with the whole body

The engine can now put the player's own figure in the picture and say which joint a point
touches. Research keeps saying the same two things: people are drawn to their own mirror
image, and big stretched moves read best. So the new game is nothing but that: icicles grow
on the eaves above your mirror image. Reach up and snap them, punch the falling ones, and
do not be under the ones you missed. A caretaker shovels snow off the roof at you.
The last ten seconds are the thaw, and whoever is still wearing a hat sees the spring.

- Every Riga winter has the tape UZMANĪBU! LĀSTEKAS! on the pavement. That is the joke.
- No moves are bound. The rules get joints as numbers and test hands, head, arms, shoulders.
- Lives are hats, worn stacked on the figure's head. A hit knocks the top one off.
- Two players stand under the same roof, each with their own hats and score.
- Gentle start: 9 s with nothing right above a head, then a beginner is spared 80% of the
  overhead ones, fading as the round gets harder.

Bots, 100 rounds each: a first-timer lasts 39 s, a middling player 53 s (4 in 10 see the
spring), a master sees it 9 times in 10. Scores 140 / 460 / 1030.

Not yet known: whether the hand reach is right for a real body (the figure is 96 units
tall, icicle tips hang 54 to 66 units above the pavement, a hand counts within 8 units).
Icicles and snow are drawn in code, not photo sprites. Worth replacing with photographed ice.

## Round 6: three games for two players

The engine runs two players since contract 3. Research said groups walk up, so the games
that gain most are the ones where two people share one picture.

| Game | For two | How it scores |
|---|---|---|
| Goda sardze | Two guards flank the monument, as the real ones do. Both get the same command at the same moment. Each has their own stars. A dismissed guard does not stop the other. | Each guard has a score, the pair's score is the sum. A post both hold pays each 50 (ABI KĀ AKMENS!). The result names a winner. |
| Kanāla pīles | Four hands in one canal, one basket. Ducks arrive 35% closer together. | The basket is the pair's score, and each player sees how many they put in. Catching one each at the same moment pays 2 extra (KOPĀ!). |
| Tirgus cirtiens | Both work the same counter, pure co-op. The tante throws 30% faster. | One till, no winner. |

Player one is amber and player two light blue everywhere (mats, cuffs, numbers). In Goda
sardze the guard who stands on the left in the room is the left guard on the screen.

Try it: `uv run engine/run.py --game goda-sardze --players 2`, then O and I bring the second
puppet in and F4 gives it the keyboard. `tools/shot.py GAME --players 2` takes the pictures.

Left for later: the other four games are built around one body in the middle of the picture
(one hare, one pigeon, one basket) and need new drawing for a second player, not only rules.

## Round 5: three of the engine's new moves, each where it fits the story

| Game | New move | What it does |
|---|---|---|
| Pēdējais tramvajs | run on the spot (`run`) | Before every stop the street clears for 3.5 s and the screen says SKRIEN! The pace fills a bar, the tram comes up to 55 px closer, and a full bar pays 80 points. A clean runner who sprints gets on the tram at the first stop. Nobody is punished for not running. |
| Goda sardze | stand on one leg (`one_leg`) | A new pose, the stork (UZ VIENAS KĀJAS!), once a round in the second half. It forgives 1.6 times more sway than the other poses. |
| Kanāla pīles | clap (`clap`) | A clap freezes every real duck in sight for 1.5 s and sends the swan off. It counts once every 8 s. Rubber ducks and loaves do not react, so a clap also shows which are fake. A player who has not clapped after 9 s is told once. |

Pēdējais tramvajs now ends at the fourth stop instead of the fifth (segments of 18 s), because
the sprints added time. Bots, 100 rounds each: a first-timer plays 46 s, a middling player 107 s,
a master 110 s and always reaches the depot. Rules versions: tramvajs 3, pīles 3.

Not yet known: how the `run` pace reads for a real person (the bar wants 60% of the sprint at
full pace, 4 steps a second), and how much a real body sways on one leg.

## Round 4: the people behind the player can join in

Research said groups walk up, not soloists, and that the ones watching decide whether
the next person steps in. Goda sardze already used the crowd. Now the six older games
do too. When the engine sees bystanders (`inp.crowd`), a line at the edge of the screen
says SKATĪTĀJI: ROKAS AUGŠĀ! and a cheer or a jump from them sends the player a gift.
Each gift has its own cooldown, so a crowd helps a few times a round and never plays
the game for the player.

| Game | The gift | Wait between gifts |
|---|---|---|
| Tirgus cirtiens | the tante throws a banana (not during the closing sale) | 12 s |
| Pēdējais tramvajs | passengers throw three talons on a clear stretch | 10 s |
| Jumta balodis | a new hat if it is lost, otherwise a row of five seeds | 10 s |
| Kanāla pīles | a loaf of bread, three ducks swim to it (not in the rush) | 18 s |
| Baravika | a mushroom rain: the next row is good in all three lanes | 15 s |
| Uz kortočkām | two seeds in the bag (rules version 2) | 10 s |

Keyboard puppet: O adds a bystander, L makes them cheer, J makes them jump. Every game
has a test for its gift. Not yet known: how often a real crowd triggers the cheer
detector, which decides whether these waits are right.

## Round 3: a seventh game, Goda sardze

Every game so far rewards moving. The research keeps saying two things that pull the
other way: bursts need rests, and the best thing a public screen can show a passer-by is
their own mirrored body. So the new game is about **not moving**, and the character on
the screen is the player's own skeleton, drawn joint for joint as a guard in a greatcoat.

You are the honour guard at the Freedom Monument (the guard was restored in 1992, so it
is 1990s Riga). The officer calls a pose: attention, hands up, arms out, squat, lean,
salute. The pose is drawn behind you as a see-through shape, so there is nothing to read.
Take it, then stand like stone while a tourist asks if you are real, a camera flashes,
a child with a balloon runs round you and a pigeon lands on your cap, which is to say on
the head of your own tracked body, wherever it is.

- Eight posts, about 50 seconds, three stars to lose (the monument's three stars).
- Quick into the pose pays more, a row of kept holds pays more, real stillness pays KĀ AKMENS.
- After the eighth post the guard changes: a won ending, with a bonus per star left.
- **The bystanders are in the game.** The engine now reports the people standing behind
  the player. They are drawn along the bottom edge, seen from the back, hands up when
  theirs are. If they cheer or jump during a hold and the guard still holds, it pays
  PUBLIKA NEPIEVEICA. The natural thing for friends to do, trying to make the guard
  laugh, is now a rule.
- Uses the engine's new `still` move for stillness and `ctx.flow` for difficulty: holds
  lengthen from 2.6 s toward 4.6 s for players who manage, and pay more.

Bots: a first-timer gets 54 s and keeps 6 of 8 holds, so nobody is thrown out early.
Not yet known: how still the real camera thinks a still person is. The detector's `limit`
in `games/goda-sardze/controls.toml` is the one number to try first.

Why not the first idea, a radio gymnastics "do as I say" game: it would have been a
seventh game about doing moves quickly, and the example game `paraugs` already is that.

## Round 2: bots, then balance from their numbers

`tools/balance.py` plays every game's pure rules with three crude bots (a first-timer
who gets 62% of things right and reacts late, an average player at 85%, a master at 98%)
and prints round length and score. The bots are not people, but they compare a rule
before and after. Median round in seconds, first-timer / average / master:

| Game | Before | After | What changed |
| --- | --- | --- | --- |
| Tirgus cirtiens | 11 / 19 / 55 | 27 / 51 / 60 | Five crates instead of three, drops are free for the first 14 s, a finished order brings a crate back |
| Pēdējais tramvajs | 21 / 81 / endless | 43 / 122 / 126 | The first three obstacles cost no carrot, the first stop comes after 14 s (then every 20 s), every stop gives a carrot back, and stop 5 is the depot: the round is won |
| Jumta balodis | 17 / 40 / 27 | 22 / 49 / 53 | Wider gaps at the start (88 instead of 74), a new hat in every district. The pigeon bot flies badly, so trust these least |
| Baravika | 90 / 90 / 65 | same | Score of the weakest tenth of first-timers went from 0 to 4,6 jars: every 2 jars are put in the cellar, where a fly agaric cannot reach |
| Kanāla pīles | 60 | 60 | Nothing: fixed length, scores 34 / 59 / 80 spread well |
| Uz kortočkām | 43 / 72 / 126 | same | Nothing: the legs end the round |

The two findings that mattered:

- **Tirgus threw first-timers out after 11 seconds.** Three crates and every dropped good
  costing one is the fruit-chopping convention, but in public it means most people never
  reach second 30, let alone the sale.
- **Pēdējais tramvajs had no end.** A good player could hold the screen for ten minutes
  while a queue watched. Now the fifth stop is the depot: the conductor gives up, the hare
  rides home, and there is a bonus for carrots left (PRĒMIJA +800 at best). A round is
  at most about two minutes, and the game finally has a punchline that pays off its title.

Still to check on the real camera: whether 62% is a fair guess for a first-timer, and the
talons height (`TOKEN_JUMP`), which assumes the jump detector's rise.

## Round 1: deeper rules in four games

**Tirgus cirtiens, customer orders.** The dish recipes existed but were invisible, so
nobody could aim for them. Now one dish at a time is the order, shown on a card top
left with its ingredients (faint until cut). The tante throws what the order needs more
often (`order_bias`), so an attentive player finishes five or more per round. Only the
order cooks; everything else still pays its price.

**Tirgus cirtiens, closing sale.** The last 8 seconds are IZPĀRDOŠANA: no kettlebells,
goods every half second, double prices, drops cost nothing. The round used to end on
the same pace it had at second 50; now it ends on its peak.

**Pēdējais tramvajs, talons.** Paper tram coupons hang at jump height: one above some
ground obstacles (a reward for a well-timed jump) and pairs in long empty stretches
(a jump nobody forced, so more movement by choice). 20 points each; every fifth gives
a lost carrot back, or 60 points with all three carrots left. A way to recover is also
quiet difficulty adjustment: careful players who stumbled early get back in.

**Kanāla pīles, both hands and streaks.** Two ducks caught by two hands within 0.3 s
bring one more duck (ABĀM ROKĀM!). Every third catch in a row without a miss, impostor
or swan brings one more. Both reward aiming over flailing and use both arms.

**Kanāla pīles, last rush.** In the last 8 seconds ducks arrive three times as often and
the basket stops leaking.

**Jumta balodis, the hat takes the first hit.** A flyer that ends in five seconds is the
worst thing a public game can do. The ushanka now absorbs the first collision; a chimney
sweep's luck is spent before the hat. Three states to lose instead of one.

All four games went to rules version 2, so their old boards are archived.

Left out this round: speed-based "power cut" in Tirgus (needs real-camera hand speeds to
set the threshold), anything in Baravika and Uz kortočkām (next round, with numbers from bots).

## Ideas waiting

- Two players in Tramvajs (two hares racing), Balodis, Baravika and Kortočkas.
- ~~Bystanders in the six older games~~ done in round 4 (the engine reports them as `inp.crowd` now).
- The moves not used yet: reach, step, steer, energy. Steer could carry a game of its own.
