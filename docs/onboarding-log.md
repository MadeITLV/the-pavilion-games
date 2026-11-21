# Onboarding log: menus, joining, tutorials, results

What changed on the shell screens (everything between games) and why. Newest first.
Screenshots of every shell screen: `uv run tools/shell_shots.py shots/` (headless, keyboard puppet).

## Round 13: eight games, long prompts on two lines

Screenshot audit after the three undiscussed games were removed: the menu now
shows two even rows of four covers (`onboarding/menu-eight-games.png`).
Four practice prompts were too wide for one big line and used to drop to the
small font, unreadable from 3 m ("SASIT PLAUKSTAS: PĪLES SASTINGST!", "ROKU
PIE MUTES: GRAUZ SĒKLIŅU!", "VICINI ROKU: AIZDZEN BALOŽUS!", "CEL ROKU UN
ĀTRI GRĀB LEJĀ!"). `wrap_prompt()` now breaks them into two big lines, after
the colon when there is one (`onboarding/practice-two-lines.png`). The step
dots under the prompt moved down a little so a cedilla (Ņ, Ļ) no longer
touches them.

## Round 12: no feet needed

R's room is too small for the camera to see feet. The engine thread now fills
in ankles below the knees, so the shell's "why can't I join" hint only fires
when the knees are missing and says "ATKĀP, LAI KAMERA REDZ TAVUS CEĻUS!".
A test (`test_join_never_asks_for_feet`) keeps any hint from asking for legs
or feet again.

## Round 11: single player only

R decided to stay with single-player games. The shell no longer invites a
second person ("PACEL ROKAS: SPĒLĒ LĪDZI!" bubble and the light-blue join
ring are gone), no longer shows a second name, and covers carry no "X2" tag.
Bystanders get no bubble while someone is playing. The two-player result
layout stays in the code but only shows in a "2p" round.

## Round 10: ten games in the menu

- **Two rows of covers** once there are more than six games (there are ten
  now): covers stay 40 units wide instead of shrinking to 27, which matters
  for pointing from 3 m. Below two rows there is room for the title and the
  record of the cover pointed at; the move figures show only in the one-row menu.
- **Cover tags**: "HITS!" on today's most played game (3 rounds or more),
  "JAUNA!" on games nobody has played yet. Counted once when the menu opens
  (`Store.play_counts`).
- The "X2" tag now shows only when two players are actually ready; with most
  games playable by two it was noise otherwise.

## Round 9: each move twice

- **Practice asks for each move twice.** Once can be luck; twice means the
  player has found the move. The first success gives a soft blip, a small ring
  and "VĒLREIZ!" (once more); two boxes beside "TU" tick green; the second
  success gives the full "LABI!". A short gap stops one jump counting twice.
  Enter still skips, and the 12 s auto-skip stays.
- The bubble over a person whose feet the camera cannot see now says
  "ATKĀP, LAI KAMERA REDZ TAVAS KĀJAS!" instead of "PACEL ROKAS!", matching
  the tracking thread's new framing hint.

## Round 8: frame cost check

R saw a lower frame rate with the webcam, so the shell screens were profiled at
1920x1080 (scale 6) with the keyboard puppet. The shell's own drawing (demo
figures, cursor, callouts, text) costs about 0.5 ms a frame. Most of the frame
is `G.present` (scaling the 8-bit layer and blitting the full-screen hd layer):
about 5 ms here, plus about 2.6 ms for the CRT overlay (`--crt off` removes it).
- Score and profile lookups on shell screens now run once per screen visit
  instead of every frame (`App.cached`).

## Round 7: a reminder when it isn't working

Following the engine thread's research notes (docs/engine-research.md): re-show
a move after several misses in a row, at the edge of the play field.

- **Coach in the corner.** When a game reports three misses in a row through
  `ctx.flow.miss()`, a small see-through box in the bottom-left corner shows
  the game's practice moves again, one after another, for 4.5 s, then fades.
  It comes back after three more misses in a row. Games that don't report
  misses (not all do yet) never show it. Test `test_coach_shows_the_moves_after_misses`.
- The see-through figures already draw above the attract carousel and the
  recorded round, as the research recommends (a live mirror pulls people in
  more than any call-to-action loop).

## Round 6: picking with a trembling hand

A camera hand pointer wobbles a few units every frame. Before, a wobble over a
button's edge or one dropped frame reset the dwell to zero, so picking with a
real camera could take several tries.

- **Sticky tiles**: the tile being held keeps the hand 6 units past its edge.
- **Grace**: a hand that slips off (or isn't seen) for under 0.3 s pauses the
  fill instead of resetting it. Moving onto another tile still switches at once.
- **Cursor pull**: while holding a tile the cursor is drawn 30% of the way to
  its centre, so the hand looks steadier and it is clear what is being picked.
- Test `test_dwell_survives_a_trembling_hand`.

## Round 5: two players and recorded rounds

Built on the engine thread's second player lock and demo tapes (contract 3).

- **Inviting a second player.** While one player is in the menu (or on the
  result or hello screen), anyone else in view gets "PACEL ROKAS: SPĒLĒ
  LĪDZI!" over their figure (quieter, every other second, so it doesn't nag
  the person choosing), and while they hold the pose a ring in the second
  player's light blue fills around their head with "TURI!". Their name shows
  bottom left in that colour.
- **Covers of games two can play** carry an "X2" tag that lights up in the
  second player's colour when two are ready. Cover size now follows the number
  of games (7 games fit at 41x55 instead of dropping to 36x48).
- **Result for two**: each player's own score in their colour under the joint
  score; the board shows "A+B" names on one line and the score on the next,
  4 entries, so 17-letter pair names fit. "CITI GAIDA RINDĀ!" (others are
  waiting) appears when the installation's turn limit is reached.
- **Recorded rounds on the attract screen.** After the carousel has gone round
  once, a recorded round plays in a frame, with the game, who played and their
  score under it, while the amber figure on the right moves exactly as that
  player did. Then the carousel comes back.

## Round 4: a reason for one more go

- **Result screen says how close it was**: "LĪDZ TAVAM LABĀKAJAM: 50" (to
  your best), "LĪDZ REKORDAM: 550" (to the record), or "TAVS LABĀKAIS!" when a
  named player beat their own best. A near miss is the strongest pull to press
  "VĒLREIZ". Lines that would collide with the name tile are left out.
- **Returning players** see "3. APMEKLĒJUMS" (3rd visit) under their greeting.

## Round 3: targets and hints

- **Today's best** on the attract carousel ("ŠODIEN: ..."), under the all-time
  record, when it is someone else: a visitor can't beat the all-time record
  on their first go, but today's is in reach. `Store.board` takes `since=`.
- **Menu with nothing pointed at** shows a green figure raising its hand to
  point, "RĀDI AR ROKU UN TURI" bigger and brighter, and "LAI BEIGTU, AIZEJ
  PROM" (to stop, just walk away), so nobody hunts for an exit.

## Round 2: pause, name entry, result

- **Pause** shows an empty spot on the floor with a blinking outline of where
  to stand, "ATGRIEZIES LAUKUMĀ", and a ring that empties over the 10 s before
  the round is dropped, with the seconds in it.
- **Name entry: "IETEIKT".** Spelling a name letter by letter with a hand
  takes a minute; one tile offers a ready Riga name (ZAĶIS, ŠPROTE, BRĒTLIŅA,
  KAIJA ...), skipping names already taken. Point again for the next one.
- **Result screen times out**: after 30 s with nobody pointing at anything it
  goes back to the game menu (walking away already ends the visit after 10 s).

## Round 1: show, don't tell

The screens told people what to do in small text. At 2 to 3 m, and for someone
who has never seen a camera game, a moving figure teaches faster than any words.

- **Animated move demos (`engine/rbg/ui.py`, `Demo`).** Every move in the
  library (jump, squat, lane, lean, flap, arms out, swing, kick, lunge, hand to
  mouth, wave, hands up, hands low) has a short looping demonstration, played by
  the same puppet the keyboard drives, so the demo is exactly the pose the
  detectors expect. Figures splay bent knees outward and draw hands and feet
  that come toward the camera bigger with rings, so squats, kicks and lunges
  read in a front view. A test checks that every library move has a demo.
- **Practice screen: "DARI TĀ!" next to "TU".** The demo figure (green) and
  the player's own figure (amber, mirrored) stand side by side, with the
  prompt big at the top and a gauge that fills to the notch where the move
  counts. Success flashes green with a burst. If the move is not landing,
  "IZLAIŽU..." and a bar appear after 7 s and it moves on at 12 s (was a silent 8 s).
- **Attract screen pulls people in.** A game carousel slides through the
  covers with the front game's record holder; a green figure on the left keeps
  raising its hands with a "PACEL ROKAS!" bubble; an amber figure on the right
  does the front game's first move. Each person the camera sees gets a bubble
  over their see-through figure: "NĀC TUVĀK!" (too far), "PAKĀP ATPAKAĻ!" (too
  close), "NĀC UZ VIDU!" (off to the side), "PACEL ROKAS!" (in the zone), and
  while joining a ring fills around their head with "TURI!".
- **Hand cursor for 3 m.** Bigger cursor with a pulsing halo, and the dwell
  shows as a ring filling around the hand, where the eye already is. Buttons
  have depth, grow when pointed at and fill with amber while the hand rests.
- **Menu.** The cover pointed at comes forward and grows; its title is drawn
  twice as big; small figures show the moves that game asks for.
- **Result screen.** The score no longer runs into the records table (it
  shrinks if long), the table has its own panel and shows 8 rows, the
  name-entry hint no longer overlaps, buttons are bigger. A new record throws
  confetti. Joining throws a burst.
- **Menu music** (from the polish thread's `sound.music("menu")`) plays on the
  attract and menu screens.
- `test_see_through_people` sat below the test runner's `__main__` block and
  never ran; moved above it (it passes).
