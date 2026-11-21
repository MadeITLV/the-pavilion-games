#!/usr/bin/env python3
"""How well does every move in the library survive a rough camera picture?

    uv run engine/tools/movecheck.py                    every move, every noise profile
    uv run engine/tools/movecheck.py --move clap --profile bad -v
    uv run engine/tools/movecheck.py --loops 30 --seeds 4

A puppet performs each move over and over (the same little scripts the "how to
play" figures use), as a small child, an adult and a tall adult, near the camera
and far from it. Each performance is read twice: once clean, once through
rbg.sources.noisy with its jitter, dropped frames, lost joints and delay. The
clean reading is what should happen; the table says how the noisy one differs:

  missed    fires (or switch-ons) that the clean reading had and the noisy one lost
  extra     fires the noisy reading invented, per minute of doing the move
  late      how much later than the clean reading a fire came (the camera's own
            delay included)
  on time   seconds the action was on, as a share of the clean reading
  idle      fires and switch-ons per minute while the player only stands, and
            while they fidget (shift, lean a little, move a hand about)

Exit code 1 if any move is over the limits given with --max-missed / --max-extra.
"""
import argparse
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.dirname(HERE)
sys.path.insert(0, ENGINE)

from rbg.headless import headless_display                 # noqa: E402

pygame = headless_display()
from rbg.frames import BodiesFrame                        # noqa: E402
from rbg.inputs import PlayerInput, build_actions         # noqa: E402
from rbg.lock import PlayerLock, ACTIVE                   # noqa: E402
from rbg.moves import LIBRARY                             # noqa: E402
from rbg.sources import Source                            # noqa: E402
from rbg.sources.keyboard import Puppet                   # noqa: E402
from rbg.sources.noisy import NoisySource, PROFILES       # noqa: E402
from rbg.ui import Demo, SCRIPTS                          # noqa: E402

K = pygame
RATE = 30.0
BODIES = (("child", 0.72), ("adult", 1.0), ("tall", 1.12))
DISTANCES = (2.0, 2.6, 3.3)
MATCH_S = 0.6            # a noisy fire this close to a clean one is the same fire, only late
WARM_S = 0.7             # the script runs this long before anything is counted
# moves whose level is on while the player just stands: being on at rest is right
RESTING = ("stand", "still")


class ScriptSource(Source):
    """A puppet that stands until told to start, then loops one move script."""
    name = "script"

    def __init__(self, kind, scale=1.0, z=2.5, seed=1):
        self.kind = kind
        self.rng = random.Random(seed)
        self.demo = Demo(kind if kind in SCRIPTS else None)
        self.puppet = self.demo.puppet = Puppet(scale, 0.0, z)
        self.puppet.mouse_hand = "right" if (self.demo.path or kind == "fidget") else None
        self.puppet.mouse_live = False
        self.started = False
        self.t = 0.0
        self.acc = 0.0
        self.last = None
        self.mouse = [200.0, 150.0]
        self.target = [200.0, 150.0]
        self.next = 1.0

    def start(self):
        self.started = True
        self.puppet.mouse_live = True
        if self.kind == "fidget":
            self.puppet.mouse = tuple(self.mouse)

    def _fidget(self, dt):
        """Shifting about without meaning anything by it."""
        p, rng = self.puppet, self.rng
        self.next -= dt
        if self.next <= 0:
            self.next = rng.uniform(0.6, 2.0)
            what = rng.choice(("hand", "hand", "lean", "shift", "rest"))
            for k in (K.K_q, K.K_e):
                p.key(k, False)
            if what == "hand":          # a hand drifts about below the shoulders
                self.target = [rng.uniform(150, 260), rng.uniform(95, 170)]
            elif what == "lean":
                p.lean_target = rng.uniform(-0.25, 0.25)
            elif what == "shift":       # a small step to the side and back
                p.home_x = rng.uniform(-0.07, 0.07) * p.k
        for i in (0, 1):
            d = self.target[i] - self.mouse[i]
            self.mouse[i] += max(-70.0 * dt, min(70.0 * dt, d))
        p.mouse = tuple(self.mouse)
        p.step(dt)

    def poll(self, now):
        if self.last is None:
            self.last = now
        self.acc += now - self.last
        self.last = now
        out = []
        step = 1.0 / RATE
        while self.acc >= step:
            self.acc -= step
            if not self.started or self.kind == "idle":
                self.puppet.step(step)
                body = self.puppet.body()
            elif self.kind == "fidget":
                self._fidget(step)
                body = self.puppet.body()
            else:
                self.demo.step(step)
                body = self.demo.body()
            out.append(BodiesFrame(now - self.acc, [body]))
        return out


def perform(kind, scale, z, seconds, profile=None, seed=1):
    """Run one script. Returns {action: dict(fires=[t], downs=[t], on=seconds)}, seconds, source."""
    src = ScriptSource(kind, scale, z, seed)
    # every body, distance and move gets its own run of bad luck
    luck = seed * 1000003 + int(scale * 100) * 1009 + int(z * 10) * 31 + sum(map(ord, kind))
    cam = NoisySource(src, profile, seed=luck) if profile else src
    lock = PlayerLock(0, auto=True)
    inp = PlayerInput(build_actions({"actions": {n.upper(): {"move": n} for n in LIBRARY}}))
    log = {n: {"fires": [], "downs": [], "on": 0.0} for n in LIBRARY}
    now, t0, last, lost = 0.0, None, None, 0
    tick = 1 / 60
    while t0 is None or now - t0 < seconds:
        now += tick
        if now > 60 and t0 is None:
            raise RuntimeError(f"{kind}: the puppet never registered")
        frames = []
        for bf in cam.poll(now):
            pf = lock.update(bf)
            if pf is not None:
                frames.append(pf)
        for e in lock.events:
            lost += e == "lost"
        lock.events.clear()
        if lock.base is None:
            continue
        if t0 is None:
            if lock.state == ACTIVE and (last is None or now - last > 0.7):
                if last is None:
                    last = now
                    continue
                t0 = now + WARM_S
                src.start()
            else:
                continue
        inp.tick(tick, frames)
        t = now - t0
        if t < 0.35 - WARM_S:   # the hands come up from hanging: not part of the move
            continue
        for name, a in inp.actions.items():
            s = log[name.lower()]
            if a.down:
                s["downs"].append(t)
            if a.is_on:
                s["on"] += tick
        for e in inp.events:
            log[e.action.lower()]["fires"].append(t)
    return log, seconds, lost, cam


def match(clean, noisy, delay, end=1e9):
    """Pair up two lists of times. Returns (matched, missed, extra, seconds late in all).
    Only clean fires from 0 to `end` are asked for, so a fire at either edge of the
    run is not counted as lost when its late twin falls outside."""
    left = list(noisy)
    hit, late = 0, 0.0
    clean = [t for t in clean if 0.0 <= t <= end]
    for t in clean:
        best = None
        for u in left:
            if abs(u - delay - t) <= MATCH_S and (best is None or abs(u - delay - t) < abs(best - delay - t)):
                best = u
        if best is not None:
            left.remove(best)
            hit += 1
            late += best - t
    return hit, len(clean) - hit, sum(1 for u in left if MATCH_S <= u - delay <= end), late


def check(moves, profiles, loops, seeds, verbose=False):
    """Returns {profile: {move: row}} and prints nothing."""
    out = {}
    for prof in profiles:
        delay = PROFILES[prof]["delay"]
        rows = {}
        idle = {m: {"idle": 0, "fidget": 0} for m in LIBRARY}
        idle_s = 0.0
        lost_n = 0
        for kind in ("idle", "fidget"):
            for bname, scale in BODIES:
                for z in DISTANCES:
                    for seed in range(1, seeds + 1):
                        clean, secs, _, _ = perform(kind, scale, z, 30.0, None, seed)
                        noisy, _, lost, _ = perform(kind, scale, z, 30.0, prof, seed)
                        lost_n += lost
                        if kind == "idle":
                            idle_s += secs
                        for m in LIBRARY:
                            extra_f = match(clean[m]["fires"], noisy[m]["fires"], delay, secs - 0.8)[2]
                            extra_d = match(clean[m]["downs"], noisy[m]["downs"], delay, secs - 0.8)[2]
                            idle[m][kind] += extra_f + extra_d
                            if verbose and (extra_f or extra_d):
                                print(f"    {prof} {kind:6} {bname} at {z} m seed {seed}: "
                                      f"{m} +{extra_f} fires +{extra_d} ons")
        for m in moves:
            period = SCRIPTS[m][0]
            tot = dict(want=0, hit=0, late=0.0, missed=0, extra=0, on_c=0.0, on_n=0.0, secs=0.0, weak=[])
            for bname, scale in BODIES:
                for z in DISTANCES:
                    for seed in range(1, seeds + 1):
                        secs = period * loops
                        clean, _, _, _ = perform(m, scale, z, secs, None, seed)
                        noisy, _, lost, _ = perform(m, scale, z, secs, prof, seed)
                        lost_n += lost
                        key = "fires" if clean[m]["fires"] else "downs"
                        hit, missed, extra, late = match(clean[m][key], noisy[m][key], delay, secs - 0.8)
                        tot["hit"] += hit
                        tot["late"] += late
                        tot["want"] += hit + missed
                        tot["missed"] += missed
                        tot["extra"] += extra
                        tot["on_c"] += clean[m]["on"]
                        tot["on_n"] += noisy[m]["on"]
                        tot["secs"] += secs
                        if len(clean[m][key]) < loops * 0.9:
                            tot["weak"].append(f"{bname}@{z}")
                        if verbose and (missed or extra):
                            print(f"    {prof} {m:14} {bname} at {z} m seed {seed}: "
                                  f"{len(clean[m][key])} wanted, {missed} missed, {extra} extra")
            n = len(BODIES) * len(DISTANCES) * seeds
            rows[m] = dict(
                kind="fire" if key == "fires" else "on",
                want=tot["want"],
                missed=tot["missed"] / tot["want"] if tot["want"] else 1.0,
                extra=tot["extra"] / (tot["secs"] / 60.0),
                late=tot["late"] / tot["hit"] if tot["hit"] else 0.0,
                on=tot["on_n"] / tot["on_c"] if tot["on_c"] > 1.0 else None,
                idle=idle[m]["idle"] / (idle_s / 60.0),
                fidget=idle[m]["fidget"] / (idle_s / 60.0),
                weak=sorted(set(tot["weak"])),
                runs=n,
            )
        out[prof] = dict(rows=rows, lost=lost_n)
    return out


def report(res):
    for prof, d in res.items():
        p = PROFILES[prof]
        print(f"\n== {prof}: {p['fps']} frames a second, jitter {p['jitter'] * 100:.1f} cm, "
              f"{p['drop'] * 100:.0f}% frames dropped, {p['delay'] * 1000:.0f} ms late; "
              f"player lost {d['lost']} times ==")
        print(f"{'move':14} {'reads':>5} {'wanted':>6} {'missed':>7} {'extra/min':>9} {'late ms':>7} {'on time':>8} "
              f"{'idle/min':>8} {'fidget/min':>10}")
        for m, r in d["rows"].items():
            on = "" if r["on"] is None else f"{100 * r['on']:.0f}%"
            print(f"{m:14} {r['kind']:>5} {r['want']:>6} {100 * r['missed']:>6.1f}% {r['extra']:>9.2f} "
                  f"{1000 * r['late']:>7.0f} {on:>8} {r['idle']:>8.2f} {r['fidget']:>10.2f}"
                  + (f"   clean reading is weak for: {', '.join(r['weak'])}" if r["weak"] else ""))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--move", action="append", help="only this move (may be given more than once)")
    ap.add_argument("--profile", action="append", choices=sorted(PROFILES))
    ap.add_argument("--loops", type=int, default=10, help="times each move is performed per body and distance")
    ap.add_argument("--seeds", type=int, default=1)
    ap.add_argument("--max-missed", type=float, help="fail if any move misses more than this share (0.1 = 10%%)")
    ap.add_argument("--max-extra", type=float, help="fail if any move invents more than this many fires a minute")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args(argv)
    moves = a.move or [m for m in LIBRARY if m in SCRIPTS]
    for m in moves:
        if m not in LIBRARY or m not in SCRIPTS:
            ap.error(f"no such move, or no script for it: {m}")
    res = check(moves, a.profile or ["good", "normal", "bad", "room"], a.loops, a.seeds, a.verbose)
    report(res)
    bad = 0
    for d in res.values():
        for m, r in d["rows"].items():
            if a.max_missed is not None and r["missed"] > a.max_missed:
                bad += 1
            if a.max_extra is not None and max(r["extra"], r["idle"], r["fidget"]) > a.max_extra:
                bad += 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
