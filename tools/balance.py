#!/usr/bin/env python3
"""Bots play every game's rules at three skill levels and print how long a
round lasts and what it scores. No engine, no window: only the pure rules.

    uv run tools/balance.py                  # every game, 40 rounds per level
    uv run tools/balance.py tramvajs -n 100  # one game (any part of its folder name)

The bots are crude stand-ins for people, good for comparing a rule change
before and after, not for predicting a real player's score:

    iesacejs   a first-timer: reacts late, misses about a third
    videjais   has played a few rounds
    meistars   near perfect

A game is healthy when a first-timer still gets about half a minute, the
average round is near a minute, and even a master's round ends.
"""
import argparse
import importlib.util
import os
import random
import statistics
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAMES = os.path.join(ROOT, "games")
DT = 1 / 30
LEVELS = ("iesacejs", "videjais", "meistars")
#            chance to do the right thing, seconds late, chance to fall for a trap
SKILL = {"iesacejs": (0.62, 0.30, 0.35), "videjais": (0.85, 0.15, 0.12), "meistars": (0.98, 0.04, 0.02)}
LIMIT = 600.0          # a round still going after this is counted as endless


def load(folder, module):
    path = os.path.join(GAMES, folder, module + ".py")
    spec = importlib.util.spec_from_file_location(folder.replace("-", "_") + "_" + module, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------- the bots
def decide(thing, chance, rng):
    """One decision per thing, remembered on the thing itself."""
    if isinstance(thing, dict):
        if "_bot" not in thing:
            thing["_bot"] = rng.random() < chance
        return thing["_bot"]
    if not hasattr(thing, "_bot"):
        thing._bot = rng.random() < chance
    return thing._bot


def forget(thing):
    if isinstance(thing, dict):
        thing["_bot"] = False
    else:
        thing._bot = False


def tirgus(level, seed):
    core = load("tirgus-cirtiens", "core")
    ok, late, fooled = SKILL[level]
    rng = random.Random(seed * 7 + 1)
    r = core.Rules(lambda key, **f: key, rng=random.Random(seed))
    plan, t = {}, 0.0
    while r.state != "done" and t < LIMIT:
        r.update(DT)
        t += DT
        for it in list(r.items):
            trap = core.GOODS[it.kind].get("forbidden")
            if not decide(it, fooled if trap else ok, rng):
                continue
            if it.low:
                if 110 < it.x < 210:                          # in reach of a low hand
                    r.swing(it.x - it.r, it.y - 2, it.x + it.r, it.y + 2)
            elif it.vy > late * 120:                      # just past the top of its arc
                r.swing(it.x - it.r, it.y - 2, it.x + it.r, it.y + 2)
    return t - 5.0, r.score, dict(dishes=r.stats["dishes"], end=r.end_reason)


def tramvajs(level, seed):
    rules = load("pedejais-tramvajs", "rules")
    ok, late, _ = SKILL[level]
    rng = random.Random(seed * 7 + 2)
    s = rules.start(seed)
    plan, t = {}, 0.0
    while not s.over and t < LIMIT:
        jump = squat = False
        for ob in s.obstacles:
            typ, width, height, extra, _ = rules.KINDS[ob.kind]
            will = decide(ob, ok, rng)
            v = s.speed + extra
            ahead = ob.x + 3 - (rules.HARE_X + rules.HARE_HALF)
            behind = ob.x + width - 3 - (rules.HARE_X - rules.HARE_HALF)
            if behind < 0 or ob.hit or not will:
                continue
            if typ == "g":
                air = 2 * rules.JUMP_V / rules.GRAVITY
                lead = (air - (width + 2 * rules.HARE_HALF) / v) / 2 + 0.02
                if 0 < ahead / v <= max(0.04, lead - late * 0.3) and s.alt <= 0:
                    jump = True
            elif ahead / v < 0.25:
                squat = True
        for tok in getattr(s, "tokens", ()):               # an unforced jump for a talons, if the way is clear
            d = (tok[0] - rules.HARE_X) / s.speed
            clear = all(abs(o.x - tok[0]) > 60 for o in s.obstacles)
            if 0.25 < d < 0.32 and clear and s.alt <= 0 and rng.random() < ok:
                jump = True
        rules.update(s, DT, jump, squat, pace=ok * 0.8)     # runs the sprint as well as it dodges
        t += DT
    return t, s.score, dict(stops=s.stops, talons=getattr(s, "taken", 0), won=getattr(s, "won", False),
                            boarded=s.boardings)


def balodis(level, seed):
    core = load("jumta-balodis", "core")
    ok, late, _ = SKILL[level]
    rng = random.Random(seed * 7 + 3)
    g = core.Balodis(seed=seed)
    t, wait, wobble = 0.0, 0.0, 0.0
    while not g.finished and t < LIMIT:
        flap, glide = None, 0.0
        wait -= DT
        ahead = [q for q in g.gates if q.x + q.w > core.PIGEON_X - 8]
        target = (ahead[0].top + ahead[0].wires) / 2 if ahead and ahead[0].x < core.PIGEON_X + 110 else 80.0
        for gl in g.gulls:                                 # a seen gull is flown around
            if 0 < gl.x - core.PIGEON_X < 130 and decide(gl, ok, rng):
                up = gl.y - 26 > 20 and (g.y <= gl.y or gl.y > 100)    # go over it, unless the sky is close
                target = gl.y - 26 if up else gl.y + 26
                break
        if wait <= 0:
            wobble = rng.uniform(-1, 1) * (1 - ok) * 60
            wait = 0.08 + late
            if not g.started or g.y + g.vy * 0.18 > target + 6 + wobble:
                flap = 0.35 + 0.4 * rng.random()
        if g.vy > 30 and g.y < target - 4:
            glide = 1.0
        g.update(DT, flap=flap, glide=glide, squat=g.fat >= 6 and rng.random() < 0.02)
        t += DT
    return t - core.CRASH_TIME, g.score, dict(metres=g.metres, home=g.won, by=g.crash_by or "-")


def piles(level, seed):
    rules = load("kanala-piles", "rules")
    ok, late, fooled = SKILL[level]
    rng = random.Random(seed * 7 + 4)
    r = rules.Round(seed)
    t, rest = 0.0, 0.0
    while not r.done and t < LIMIT:
        hands, lunges = {}, set()
        rest -= DT
        if r.phase == "SPELE" and rest <= 0:
            seen = [s for s in r.swimmers if 80 < s.x < rules.W - 80 and s.scared <= 0]
            want = [s for s in seen if s.kind in rules.REAL or rng.random() < fooled * 0.5]
            if want:
                s = min(want, key=lambda s: abs(s.x - rules.W / 2))
                hand = "R" if s.x > rules.W / 2 else "L"
                off = 0 if rng.random() < ok else rng.choice((-1, 1)) * rng.uniform(100, 180)
                hands[hand] = (s.x + off, s.y)
                lunges.add(hand)
                rest = 0.55 + late * 2 + rng.uniform(0, 0.4)
        r.update(DT, hands, lunges)
        t += DT
    return t - rules.COUNTDOWN - rules.VERDICT, r.score, dict(hours=r.hour, caught=r.caught, pairs=getattr(r, "pairs", 0), fines=r.fines)


def baravika(level, seed):
    core = load("baravika", "core")
    ok, late, fooled = SKILL[level]
    rng = random.Random(seed * 7 + 5)
    r = core.Rules(seed=seed)
    plan, t, down, lane = {}, 0.0, 0.0, 0
    while not r.finished and t < LIMIT:
        squat, hands = 0.0, 0.0
        down -= DT
        near = [i for i in r.items if i["state"] == "grow" and i["z"] <= core.PICK_FAR - late * 0.25]
        todo = []
        for it in near:
            good = it["kind"] in core.GOOD or it["kind"] == "milzis" or it["kind"] in core.JUNK
            if decide(it, ok if good else fooled, rng) and it["z"] >= core.PICK_NEAR:
                todo.append(it)
        if r.haul:
            squat, hands = (1.0, 1.0) if r.haul["progress"] < 1.0 else (0.0, 0.0)
        elif todo and down <= 0:
            it = todo[0]
            lane = it["lane"] * (-1 if r.trip > 0 else 1)
            squat, hands = 1.0, 1.0 if it["kind"] == "milzis" else 0.0
            if it["kind"] != "milzis":
                forget(it)
                down = 0.5
        r.update(DT, {"lane": lane, "squat": squat, "hands_low": hands})
        t += DT
    return t - core.END_CARD_S, r.score, dict(basket=r.basket, giant=r.has_giant, flies=r.counts["musmire"])


def kortockas(level, seed):
    rules = load("uz-kortockam", "rules")
    ok, late, _ = SKILL[level]
    rng = random.Random(seed * 7 + 6)
    r = rules.Round(seed)
    legs = {"iesacejs": 35, "videjais": 60, "meistars": 110}[level] * rng.uniform(0.8, 1.25)
    plan, t, seed_wait = {}, 0.0, 0.0
    while not r.over and t < LIMIT:
        ev = r.event
        depth, lean, events = (1.0 if r.t < legs else 0.0), 0.0, set()
        seed_wait -= DT
        if seed_wait <= 0:
            events.add("SEKLINA")
            seed_wait = 0.5 + late * 3
        if ev:
            if decide(ev, ok, rng) and ev["t"] > late * 2:
                if ev["kind"] == "TRAMVAJS":
                    lean = ev["side"] * 0.8
                elif ev["kind"] == "VECMAMINA":
                    depth = 0.0
                elif ev["kind"] == "BALOZI":
                    events = {"VICINI"}
        r.update(DT, depth, lean, events)
        t += DT
    return r.t, r.score, dict(seeds=r.seeds, stage=r.stage)


def sardze(level, seed):
    rules = load("goda-sardze", "rules")
    ok, late, _ = SKILL[level]
    rng = random.Random(seed * 7 + 7)
    body = {"MIERA": {}, "ROKAS_AUGSA": {"hands_up": 1.0}, "ROKAS_SANOS": {"arms_out": 1.0},
            "TUPIENS": {"squat": 0.8}, "SVERIES_L": {"lean": -0.7}, "SVERIES_R": {"lean": 0.7},
            "SALUTS": {"salute": 0.9}, "STARKIS": {"one_leg": 1.0}}
    r = rules.Round(seed)
    t, post, will, flinch = 0.0, -1, True, 0.0
    while not r.done and t < LIMIT:
        if r.post != post:                                  # one decision per post: will this hold be kept?
            post, will = r.post, rng.random() < ok ** 0.5
            flinch = rng.uniform(0.3, 0.9)
        pose, motion = {}, 0.2 + (1 - ok) * 1.2
        if r.phase == "CALL" and r.t > 0.5 + late * 4 + rng.random() * 0.3:
            pose = body[r.pose]
        elif r.phase == "HOLD":
            pose = body[r.pose]
            if not will and r.hold_progress > flinch:
                motion = 3.0
        r.update(DT, pose, motion)
        t += DT
    return r.clock - rules.END_CARD, r.score, dict(held=r.held, stone=r.stone, won=r.won)


def lastekas(level, seed):
    rules = load("lastekas", "rules")
    ok, late, _ = SKILL[level]
    rng = random.Random(seed * 7 + 8)
    r = rules.Round(seed)
    ht, cx, t, play = 96.0, 160.0, 0.0, 0.0

    def body(cx, reach=None):
        def at(x, y):
            return (cx + x * ht, rules.FLOOR - y * ht)
        b = {"nose": at(0, 0.92), "l_shoulder": at(-0.11, 0.80), "r_shoulder": at(0.11, 0.80),
             "l_elbow": at(-0.14, 0.63), "r_elbow": at(0.14, 0.63),
             "l_wrist": at(-0.14, 0.47), "r_wrist": at(0.14, 0.47)}
        if reach:
            b["r_wrist"] = reach
        return b

    while not r.done and t < LIMIT:
        reach, go = None, 0.0
        for c in r.icicles:
            will = decide(c, ok, rng)
            dx = c.x - cx
            if c.state == "fall":
                if will and abs(dx) < 16:                      # step out from under it
                    go = -1.0 if dx >= 0 else 1.0
            elif will and c.len >= rules.TOUCH_LEN + late * 20 and abs(dx) < 50 and reach is None:
                reach = (c.x, c.tip)                           # a hand up to the one within reach
        s = r.snow
        if s and s["state"] == "warn" and s["x"] - 4 <= cx <= s["x"] + rules.SNOW_W + 4 and decide(s, ok, rng):
            go = -1.0 if cx < s["x"] + rules.SNOW_W / 2 else 1.0
        cx = max(100.0, min(220.0, cx + go * 90.0 * DT))
        if r.phase == "PLAY":
            play += DT
        r.update(DT, [body(cx, reach)])
        t += DT
    return play, r.score, dict(snapped=r.snaps, hits=r.hits, spring=r.won)


def rosme(level, seed):
    rules = load("rita-rosme", "rules")
    ok, late, _ = SKILL[level]
    rng = random.Random(seed * 7 + 9)
    r = rules.Round(seed)
    pace = {"iesacejs": 0.6, "videjais": 1.0, "meistars": 1.5}[level]     # of the base norm
    t, due, side = 0.0, 0.0, 1

    while not r.done and t < LIMIT:
        p = {"fired": set(), "lean": 0.0, "one_leg": 0.0, "still": 0.0}
        if r.phase == "WORK" and r.t >= late * 3:
            kind, norm = rules.EXERCISES[r.key]
            if kind == "hold":
                level_ = 1.0 if rng.random() < ok ** 0.05 else 0.0        # wobbles now and then
                p["one_leg"] = p["still"] = level_
            else:
                due -= DT
                if due <= 0:
                    due = rules.WORK / (norm * pace) * rng.uniform(0.8, 1.2)
                    if kind == "sway":
                        side = -side
                    else:
                        p["fired"].add(r.key)
                p["lean"] = 0.6 * side if kind == "sway" else 0.0
        elif r.phase == "FREE":
            due -= DT
            if due <= 0:
                due = 0.5 / pace
                p["fired"].add(rng.choice(rules.HARD + rules.WARM[:2]))
        r.update(DT, [p], 0.0)
        t += DT
    return t - rules.END_CARD, r.score, dict(norms=r.norms[0], reps=r.total_reps[0])


def divans(level, seed):
    rules = load("divans", "rules")
    ok, late, _ = SKILL[level]
    rng = random.Random(seed * 7 + 10)
    r = rules.Round(seed)
    queue, t = [], 0.0
    while not r.done and t < LIMIT:
        skipped = [th for th in r.things if not decide(th, ok ** 0.5, rng)]     # some things are not noticed
        for th in skipped:
            th.done, th._was = True, th.done
        want = rules.carry(r, margin=3.0 + 6.0 * ok)
        for th in skipped:
            th.done = th._was
        queue.append([y + rng.uniform(-1, 1) * 14 * (1 - ok) for y in want])    # shaky arms
        hold = queue[0] if len(queue) <= late * 2 / DT else queue.pop(0)        # and a late reaction
        r.update(DT, hold)
        t += DT
    return r.play, r.score, dict(floor=r.floor, home=r.won, bumps=r.bumps, cat=r.cat_floors)


def mikrins(level, seed):
    rules = load("mikrins", "rules")
    ok, late, _ = SKILL[level]
    rng = random.Random(seed * 7 + 11)
    r = rules.Round(seed)
    queue, t = [], 0.0
    while not r.done and t < LIMIT:
        hidden = [th for th in r.things if not decide(th, ok ** 0.5, rng)]      # some things are seen too late
        for th in hidden:
            th._was, th.done = th.done, th.done or th.z > 0.5
        steer = rules.driver(r, care=ok) + rng.uniform(-1, 1) * 0.5 * (1 - ok)
        for th in hidden:
            th.done = th._was
        queue.append(steer)
        hold = queue[0] if len(queue) <= late / DT else queue.pop(0)
        r.update(DT, hold)
        t += DT
    return r.drive, r.score, dict(last_stop=r.won, carried=r.carried, missed=r.missed, crashes=r.crashes,
                                  potholes=r.bumps)


BOTS = {"tirgus-cirtiens": tirgus, "pedejais-tramvajs": tramvajs, "jumta-balodis": balodis,
        "kanala-piles": piles, "baravika": baravika, "uz-kortockam": kortockas,
        "goda-sardze": sardze, "lastekas": lastekas, "rita-rosme": rosme, "divans": divans, "mikrins": mikrins}


# ---------------------------------------------------------------- the report
def measure(name, n):
    rows = {}
    for level in LEVELS:
        runs = [BOTS[name](level, seed) for seed in range(n)]
        rows[level] = runs
    return rows


def report(name, rows):
    print(f"\n{name}")
    print(f"  {'':9} {'round, s':>22}   {'score':>24}")
    print(f"  {'':9} {'median':>7} {'10%':>6} {'90%':>6}   {'median':>8} {'10%':>7} {'90%':>7}   notes")
    for level, runs in rows.items():
        secs = sorted(r[0] for r in runs)
        score = sorted(r[1] for r in runs)

        def pct(v, p):
            return v[min(len(v) - 1, int(len(v) * p))]

        notes = {}
        for _, _, d in runs:
            for k, v in d.items():
                if isinstance(v, bool) or not isinstance(v, (int, float)):
                    notes.setdefault(k, {}).setdefault(v, 0)
                    notes[k][v] += 1
                else:
                    notes.setdefault(k, []).append(v)
        bits = []
        for k, v in notes.items():
            if isinstance(v, list):
                bits.append(f"{k} {statistics.mean(v):.1f}")
            else:
                bits.append(k + " " + "/".join(f"{a}:{b}" for a, b in sorted(v.items(), key=lambda kv: -kv[1])[:3]))
        endless = sum(1 for s in secs if s >= LIMIT - 10)
        if endless:
            bits.append(f"ENDLESS {endless}/{len(runs)}")
        print(f"  {level:9} {statistics.median(secs):7.0f} {pct(secs, 0.1):6.0f} {pct(secs, 0.9):6.0f}   "
              f"{statistics.median(score):8.0f} {pct(score, 0.1):7.0f} {pct(score, 0.9):7.0f}   {', '.join(bits)}")


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("games", nargs="*", help="part of a game's folder name; none means all")
    p.add_argument("-n", type=int, default=40, help="rounds per level")
    a = p.parse_args()
    names = [n for n in BOTS if not a.games or any(g in n for g in a.games)]
    for name in names:
        report(name, measure(name, a.n))


if __name__ == "__main__":
    main()
