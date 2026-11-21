# What makes a camera game work: research notes for the engine

Read on 2026-11-21 by the engine thread. Each finding says where it comes from and
what the engine does about it, or what is still open. The Kinect articles are from
2012; their numbers (15 pictures a second, 100 ms) are of that device, the lessons
are not.

Sources:
- S1 [Designing Kinect games: challenges and lessons](https://www.gamedeveloper.com/design/designing-kinect-games-challenges-and-lessons)
- S2 [Kinect game design tips from Dance Central's designer-coder](https://www.gamedeveloper.com/design/kinect-game-design-tips-from-em-dance-central-em-s-designy-coder-)
- S3 [Design principles from Mini Ninjas Adventures](https://www.gamedeveloper.com/design/designing-kinect-games-design-principles-from-mini-ninjas-adventures)
- S4 [Looking Glass: a field study on noticing interactivity of a shop window (Müller et al., CHI 2012)](https://www.medien.ifi.lmu.de/pubdb/publications/pub/mueller2012chi/mueller2012chi.pdf)
- S5 [The honeypot effect: how people approach interactive installations](https://rxd.architectuur.kuleuven.be/research/thehoneypoteffect/)
- S6 [Kinect gestural UI: first impressions (Nielsen Norman Group)](https://www.nngroup.com/articles/kinect-gestural-ui-first-impressions/)

## Being seen

| Finding | Source | In the engine |
| --- | --- | --- |
| People notice a display is interactive fastest from their own mirror image: 1.2 s, against 1.6 s for a silhouette and 2.8 s for an avatar. In the field a mirror image drew 90% more interactions than a "come and play" loop, a silhouette 47% more. | S4 | The see-through figures of everyone in view are on by default on the attract and menu screens. Keep them there; do not trade them for a call to action. |
| Most people notice by seeing their own image, not someone else's. Feedback tied to a body part is understood faster than anything abstract. | S4 | `g.figure(inp)` and `inp.touch` put the player's own body in a game (round 3). |
| A few seconds without a response reads as broken; people give a display 15 to 60 seconds. | S4 | Registration is 1.5 s of hands up. The kiosk watchdog brings the attract screen back. |
| Passers-by walk 1.4 m a second, notice late and walk back. | S4 | The camera sees about 3 m sideways at 2.5 m, so a walker is in view about 2 s. The figures must show at once, before any body is "complete". They do. |
| Players watching the game miss a big warning elsewhere on the screen. | S6 | Open: pause and "step back" hints should sit where the player is looking. For the menus thread. |

## Forgiving the body

| Finding | Source | In the engine |
| --- | --- | --- |
| The error of a skeleton is too big for small gestures; big, stretched moves read best and feel best. | S1, S3 | The library is whole-body moves, thresholds in body lengths. `engine/tools/session.py peaks` shows how real bodies clear them. |
| Moves that look alike cannot be told apart. Look only for the one or two moves that matter in each moment. | S3 | New: `inp.listen("LEC")` keeps every other action quiet until `inp.listen()`. |
| Plan for about a tenth of a second of delay; cause and effect further apart than 50 to 100 ms stop feeling connected. | S2, S4 | New: `inp.recent("LEC", 0.2)` counts a move made a moment before its instant. Open: start a part of the reaction at the first sign of a move (the crouch before a jump). |
| Let the player's limbs drive what is on the screen first, then hand over to an animation. | S2, S3 | `g.figure(inp)` and the hand pointers are live; a game can blend from them. |
| Music lets the game expect the next move and hides delay; repeat an action on the beat instead of one exact trigger. | S2 | Open: a beat clock from the music loop (`ctx.beat`), with the visuals and sound thread. |
| Dwell with a closing ring is the most used way to confirm; targets that pull the hand in forgive a shaky arm. | S6 | Dwell with a ring is in. Open: magnetic tiles in the menus. |
| Players bend a taught gesture over time; teach again now and then. | S1 | The practice screen runs once per visit. Open: show the move demo again after several misses in a row (`ctx.flow.streak` is the signal). |

## Other people

| Finding | Source | In the engine |
| --- | --- | --- |
| Almost nobody plays alone: groups of 2 to 5 arrive together and a single-player design breaks. | S4 | Two players (round 2), the crowd (round 1). Open: more than two. |
| People watch from the side, out of the frame, then join behind the players. Watching turns into playing, even days later. | S4, S5 | `inp.crowd` gives watchers something to do. `app.turn_over` asks a player to make room. The demo tapes show yesterday's best round. |
| People start with small movements and get bolder over seconds to minutes. | S4 | `ctx.flow` starts gentle and climbs; children start gentler. |
| An interaction lasts 31 s on average; many last seconds, some many minutes. | S4 | Rounds are 30 to 90 s. `engine/tools/stats.py` reports real round and visit lengths and how many rounds are left early. |

## Not answered by these sources

- How long a round a body can take before it wants a rest. New: `inp.exertion` (0 to 1,
  the last quarter minute) lets a game ease off after a hard stretch, and the journal
  will show where people walk away.
- Taking turns among more than two people.
