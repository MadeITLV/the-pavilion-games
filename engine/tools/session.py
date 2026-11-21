#!/usr/bin/env python3
"""Look inside a session recorded with --record, to tune moves and games.

    uv run engine/tools/session.py info  FILE              what is in the file
    uv run engine/tools/session.py moves FILE              every library move, when it fired
    uv run engine/tools/session.py moves FILE --game ID    the moves as that game binds them
    uv run engine/tools/session.py peaks FILE              how high, deep and fast this body
                                                           really moved, against the thresholds
    uv run engine/tools/session.py play  FILE --game ID    play the game with the recording

A recording holds skeleton numbers only, no pictures. Make one with
    uv run engine/run.py --input webcam --record session.jsonl
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.dirname(HERE)
sys.path.insert(0, ENGINE)

from rbg.frames import JOINTS                              # noqa: E402
from rbg.headless import Round, follow, headless_display   # noqa: E402
from rbg.inputs import PlayerInput, build_actions          # noqa: E402
from rbg.lock import ACTIVE                                # noqa: E402
from rbg.moves import LIBRARY                              # noqa: E402
from rbg.sources.replay import ReplaySource                # noqa: E402

GAMES = os.path.join(os.path.dirname(ENGINE), "games")


def load(path):
    return ReplaySource(path, loop=False)


def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))] if xs else 0.0


def info(a):
    src = load(a.file)
    fr = src.frames
    span = fr[-1].t - fr[0].t
    gaps = [b.t - x.t for x, b in zip(fr, fr[1:])]
    print(f"{a.file}: {len(fr)} frames over {span:.1f} s "
          f"({len(fr) / span if span else 0:.1f} a second)")
    if gaps:
        print(f"frame gap: usual {pct(gaps, 0.5) * 1000:.0f} ms, 95% under "
              f"{pct(gaps, 0.95) * 1000:.0f} ms, longest {max(gaps) * 1000:.0f} ms")
    counts = {}
    ids = {}
    missing = {n: 0 for n in JOINTS}
    nbodies = 0
    for f in fr:
        counts[len(f.bodies)] = counts.get(len(f.bodies), 0) + 1
        for b in f.bodies:
            nbodies += 1
            first, last, n = ids.get(b.track_id, (f.t, f.t, 0))
            ids[b.track_id] = (first, f.t, n + 1)
            for n_ in JOINTS:
                if n_ not in b.joints:
                    missing[n_] += 1
    print("bodies in view: " + ", ".join(f"{k}: {100 * v / len(fr):.0f}%" for k, v in sorted(counts.items())))
    print(f"track ids: {len(ids)}")
    for tid, (first, last, n) in sorted(ids.items(), key=lambda x: x[1][0])[:12]:
        print(f"  id {tid}: {first - fr[0].t:6.1f} s to {last - fr[0].t:6.1f} s, {n} frames")
    miss = [(n, 100 * c / nbodies) for n, c in missing.items() if nbodies and c / nbodies > 0.02]
    if miss:
        print("joints often missing: " + ", ".join(f"{n} {p:.0f}%" for n, p in miss))
    state, changes = None, []
    for bf, pf, lock in follow(fr, auto=not a.pose):
        if lock.state != state:
            state = lock.state
            changes.append((bf.t - fr[0].t, state))
    print("player lock: " + ", ".join(f"{t:.1f}s {s}" for t, s in changes[:20]))
    for m in src.marks[:40]:
        rest = {k: v for k, v in m.items() if k not in ("m", "t")}
        print(f"  mark {m['t'] - fr[0].t:7.1f} s  {m['m']}  {rest or ''}")
    return 0


def _actions(a):
    if a.game:
        headless_display()
        from rbg.loader import GameSpec
        spec = GameSpec(os.path.join(a.games, a.game))
        spec.load()
        return spec.actions()
    return build_actions({"actions": {n.upper(): {"move": n} for n in LIBRARY}})


def moves(a):
    src = load(a.file)
    inp = PlayerInput(_actions(a))
    t0 = src.frames[0].t
    stats = {n: {"fires": 0, "downs": 0, "on": 0.0, "max": 0.0} for n in inp.actions}
    last = None
    seen = 0.0
    for bf, pf, lock in follow(src.frames, auto=not a.pose):
        dt = 0.0 if last is None else min(0.2, bf.t - last)
        last = bf.t
        if pf is None:
            continue
        seen += dt
        inp.tick(dt, [pf])
        for n, act in inp.actions.items():
            s = stats[n]
            s["max"] = max(s["max"], act.level)
            s["on"] += dt if act.is_on else 0.0
            if act.down:
                s["downs"] += 1
                if a.verbose:
                    print(f"{bf.t - t0:8.2f}  {n:16} on")
        for e in inp.events:
            stats[e.action]["fires"] += 1
            if not a.quiet:
                extra = f" {e.side}" if e.side else ""
                print(f"{bf.t - t0:8.2f}  {e.action:16} fired{extra}  strength {e.strength:.2f}")
    print(f"\nplayer seen for {seen:.1f} s")
    print(f"{'action':18} {'fires':>6} {'turned on':>10} {'seconds on':>11} {'top level':>10}")
    for n, s in stats.items():
        print(f"{n:18} {s['fires']:>6} {s['downs']:>10} {s['on']:>11.1f} {s['max']:>10.2f}")
    return 0


def _peaks(series, floor):
    """Tops of the bumps in a signal that rise above floor."""
    out, top = [], None
    for v in series:
        if v > floor:
            top = v if top is None else max(top, v)
        elif top is not None:
            out.append(top)
            top = None
    if top is not None:
        out.append(top)
    return out


def peaks(a):
    from rbg.moves import _HandSpeed
    import math
    src = load(a.file)
    sig = {"jump rise (leg lengths)": [], "squat depth (leg lengths)": [],
           "hand speed (arm lengths/s)": [], "hands dropping together (arm lengths/s)": [],
           "foot speed (leg lengths/s)": [], "reach to camera (arm lengths)": [],
           "sideways step (body heights)": [], "lean (degrees)": [], "foot lift (leg lengths)": []}
    hs = _HandSpeed()
    prev_ank, last = {}, None
    for bf, pf, lock in follow(src.frames, auto=not a.pose):
        dt = 0.0 if last is None else bf.t - last
        last = bf.t
        if pf is None or dt <= 0 or dt > 0.2:
            hs.prev.clear()
            prev_ank.clear()
            continue
        f = pf
        sig["jump rise (leg lengths)"].append(-f.hip_drop)
        sig["squat depth (leg lengths)"].append(f.hip_drop)
        sig["sideways step (body heights)"].append(abs(f.offset_x))
        sig["lean (degrees)"].append(abs(f.lean_deg))
        vl, hl, _ = hs.step(f, "left", dt)
        vr, hr, _ = hs.step(f, "right", dt)
        sig["hand speed (arm lengths/s)"].append(max(math.hypot(vl[0], vl[1]), math.hypot(vr[0], vr[1])))
        sig["hands dropping together (arm lengths/s)"].append(min(-vl[1], -vr[1]))
        sig["reach to camera (arm lengths)"].append(max(hl[2], hr[2]))
        fs, lift = 0.0, 0.0
        for s in ("l", "r"):
            p = f.j(s + "_ankle")
            rel = tuple(c - h for c, h in zip(p, f.hip))
            q = prev_ank.get(s)
            prev_ank[s] = rel
            if q is not None:
                fs = max(fs, math.dist(rel, q) / dt / f.base.leg)
            lift = max(lift, (p[1] - f.base.ankle_y) / f.base.leg)
        sig["foot speed (leg lengths/s)"].append(fs)
        sig["foot lift (leg lengths)"].append(lift)
    rules = [("jump rise (leg lengths)", 0.05, "jump min_rise", 0.10),
             ("squat depth (leg lengths)", 0.10, "squat on x full", 0.45 * 0.40),
             ("hand speed (arm lengths/s)", 1.5, "swing min_speed", 3.0),
             ("hands dropping together (arm lengths/s)", 1.0, "flap min_speed", 2.0),
             ("foot speed (leg lengths/s)", 1.2, "kick min_speed", 2.5),
             ("reach to camera (arm lengths)", 0.3, "lunge min_reach", 0.55),
             ("sideways step (body heights)", 0.08, "lane step", 0.22),
             ("lean (degrees)", 6.0, "lean full", 25.0),
             ("foot lift (leg lengths)", 0.04, "run min_lift", 0.10)]
    print("Each line: how many separate bumps the signal made, how big they were,")
    print("and how many of them clear the library's default threshold.\n")
    print(f"{'signal':42} {'bumps':>5} {'small':>7} {'usual':>7} {'big':>7}   threshold")
    for name, floor, label, thr in rules:
        pk = _peaks(sig[name], floor)
        if not pk:
            print(f"{name:42} {0:>5}")
            continue
        over = sum(1 for p in pk if p >= thr)
        print(f"{name:42} {len(pk):>5} {pct(pk, 0.1):>7.2f} {pct(pk, 0.5):>7.2f} {pct(pk, 0.9):>7.2f}   "
              f"{label} {thr:g}: {over} of {len(pk)} clear it")
    rest = sorted(abs(v) for v in sig["jump rise (leg lengths)"])
    if rest:
        print(f"\nhips at rest wander about {pct(rest, 0.5):.3f} leg lengths (half of all frames are under this)")
    return 0


def play(a):
    if not a.game:
        raise SystemExit("play needs --game ID")
    headless_display()
    from rbg.loader import GameSpec
    spec = GameSpec(os.path.join(a.games, a.game))
    spec.load()
    src = load(a.file)
    src.loop = a.loop
    span = src.frames[-1].t - src.frames[0].t
    rnd = Round(spec, seed=a.seed, draw=not a.no_draw)
    rnd.lock.auto = not a.pose
    res = rnd.run(src, a.seconds if a.loop else span + 1.0)
    fires = {}
    for _, e in rnd.events:
        fires[e.action] = fires.get(e.action, 0) + 1
    tm = rnd.timing()
    print(f"{spec.id}, seed {a.seed}: " + (f"score {spec.format_score(int(res.score))}, detail {res.detail}"
                                          if res else "the round did not end") +
          f", {rnd.t:.1f} s played")
    print("fires: " + (", ".join(f"{k} {v}" for k, v in sorted(fires.items())) or "none"))
    print(f"flow: started {rnd.flow.start:.2f}, ended {rnd.flow.level:.2f}, "
          f"{rnd.flow.hits} hits, {rnd.flow.misses} misses")
    print(f"frame cost: update {tm['update_ms']:.2f} ms, draw {tm['draw_ms']:.2f} ms, "
          f"worst {tm['worst_ms']:.1f} ms")
    if rnd.lock.state != ACTIVE and rnd.lock.base is None:
        print("nobody was registered: try --pose if the recording starts with the hands-up pose,"
              " or check `info`")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["info", "moves", "peaks", "play"])
    ap.add_argument("file")
    ap.add_argument("--game", help="a game id: use its controls.toml")
    ap.add_argument("--games", default=GAMES)
    ap.add_argument("--pose", action="store_true",
                    help="register only on the hands-up pose, as the menu does "
                         "(default: lock onto the first whole body in the zone)")
    ap.add_argument("--quiet", action="store_true", help="moves: only the summary table")
    ap.add_argument("--verbose", action="store_true", help="moves: also print when an action turns on")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--seconds", type=float, default=300.0)
    ap.add_argument("--loop", action="store_true", help="play: repeat the recording until the round ends")
    ap.add_argument("--no-draw", action="store_true")
    a = ap.parse_args(argv)
    return {"info": info, "moves": moves, "peaks": peaks, "play": play}[a.command](a)


if __name__ == "__main__":
    sys.exit(main())
