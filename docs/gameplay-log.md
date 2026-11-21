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

- Bots that play each game at three skill levels, to measure round length and score spread.
- A warm-up game built from moves no game uses yet (hands_up, arms_out, kick, lean together).
- Two-player rules for each game, once the engine runs two players.
- Bystander effects: people standing behind the player change the scene.
