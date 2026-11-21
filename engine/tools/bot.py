#!/usr/bin/env python3
"""A bot that plays every game with the keyboard puppet, with no window.

    uv run engine/tools/bot.py                      every game, 3 seeds each
    uv run engine/tools/bot.py --game baravika --seeds 10 --seconds 240
    uv run engine/tools/bot.py --still              a player who never moves

It finds crashes, rounds that never end and slow frames long before a person
does. The bot is not clever: it presses the keys for the moves a game binds,
at random. Exit code 1 if any round raised an error.
"""
import argparse
import os
import random
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.dirname(HERE)
sys.path.insert(0, ENGINE)

from rbg.headless import Round, headless_display          # noqa: E402

pygame = headless_display()
from rbg.loader import discover                           # noqa: E402
from rbg.sources.keyboard import KeyboardSource           # noqa: E402

K = pygame
# move -> list of (keys, shortest hold, longest hold); a hold of 0 is a tap
KEYS = {
    "jump": [((K.K_SPACE,), 0, 0)],
    "squat": [((K.K_DOWN,), 0.3, 1.2)],
    "stand": [((K.K_DOWN,), 0.3, 0.8)],
    "lane": [((K.K_LEFT,), 0, 0), ((K.K_RIGHT,), 0, 0)],
    "lean": [((K.K_q,), 0.3, 1.5), ((K.K_e,), 0.3, 1.5)],
    "flap": [((K.K_f,), 0, 0), ((K.K_r,), 0, 0)],
    "arms_out": [((K.K_g,), 0.4, 2.0)],
    "kick": [((K.K_a,), 0, 0), ((K.K_d,), 0, 0)],
    "lunge": [((K.K_x,), 0, 0)],
    "hand_to_mouth": [((K.K_m,), 0, 0)],
    "wave": [((K.K_v,), 0.8, 1.6)],
    "hands_up": [((K.K_u,), 0.4, 1.5)],
    "hands_low": [((K.K_DOWN, K.K_b), 0.5, 1.2)],
    "run": [((K.K_t,), 0.8, 3.0)],
    "clap": [((K.K_c,), 0, 0)],
    "one_leg": [((K.K_z,), 0.5, 2.5)],
    "reach": [((K.K_h,), 0.3, 1.0), ((K.K_y,), 0.3, 1.0)],
    "step": [((K.K_w,), 0, 0), ((K.K_s,), 0, 0)],
    "steer": [((K.K_COMMA,), 0.3, 1.5), ((K.K_PERIOD,), 0.3, 1.5)],
}


class Bot:
    def __init__(self, spec, source, rng, busy=1.0, still=False):
        self.src, self.rng, self.still = source, rng, still
        moves = {a.get("move") for a in (spec.controls.get("actions") or {}).values()}
        self.choices = [c for m in sorted(m for m in moves if m in KEYS) for c in KEYS[m]]
        self.hands = True                       # every game may read the pointers
        self.busy = busy
        self.wait = 0.5
        self.held = []                          # [(keys, time left)]
        self.mouse = [200.0, 110.0]
        self.target = [200.0, 110.0]
        self.fast = 0.0

    def __call__(self, rnd, dt=1 / 60):
        if self.still or rnd.lock.base is None:
            return
        p, rng = self.src.puppet, self.rng
        for h in self.held:
            h[1] -= dt
        for keys, left in [h for h in self.held if h[1] <= 0]:
            for k in keys:
                p.key(k, False)
        self.held = [h for h in self.held if h[1] > 0]
        self.wait -= dt
        if self.wait <= 0 and self.choices:
            self.wait = rng.uniform(0.15, 1.4) / self.busy
            keys, lo, hi = rng.choice(self.choices)
            if not any(set(keys) & set(h[0]) for h in self.held):
                for k in keys:
                    p.key(k, True)
                self.held.append([keys, rng.uniform(lo, hi) if hi else 0.05])
        # the mouse hand wanders, now and then in a fast slash
        if rng.random() < dt * 1.2:
            self.target = [rng.uniform(20, 300), rng.uniform(20, 160)]
            self.fast = 1.0 if rng.random() < 0.4 else 0.0
            if rng.random() < 0.15:
                p.key(K.K_TAB, True)
        speed = (900.0 if self.fast else 160.0) * dt
        for i in (0, 1):
            d = self.target[i] - self.mouse[i]
            self.mouse[i] += max(-speed, min(speed, d))
        self.src.set_mouse(*self.mouse)


def play(spec, seed, seconds, still=False, busy=1.0, draw=True):
    src = KeyboardSource()
    rnd = Round(spec, seed=seed, draw=draw)
    bot = Bot(spec, src, random.Random(seed * 7919 + 1), busy=busy, still=still)
    res = rnd.run(src, seconds, on_tick=bot)
    return rnd, res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--games", default=os.path.join(os.path.dirname(ENGINE), "games"))
    ap.add_argument("--game", action="append", help="only this game (may be given more than once)")
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--seconds", type=float, default=240.0, help="give up on a round after this long")
    ap.add_argument("--busy", type=float, default=1.0, help="how often the bot moves; 2 is twice as often")
    ap.add_argument("--still", action="store_true", help="a player who registers and then does nothing")
    ap.add_argument("--no-draw", action="store_true", help="skip drawing (rules only, much faster)")
    a = ap.parse_args(argv)
    specs, errors = discover(a.games)
    for e in errors:
        print("FAIL  not loaded:", e)
    bad = len(errors)
    print(f"{'game':20} {'seed':>4} {'score':>10} {'round s':>8} {'update ms':>9} {'draw ms':>8} "
          f"{'worst ms':>8}  fires")
    for spec in specs:
        if a.game and spec.id not in a.game:
            continue
        for seed in range(1, a.seeds + 1):
            try:
                rnd, res = play(spec, seed, a.seconds, a.still, a.busy, not a.no_draw)
            except Exception:
                bad += 1
                print(f"{spec.id:20} {seed:>4} CRASH")
                traceback.print_exc()
                continue
            tm = rnd.timing()
            fires = {}
            for _, e in rnd.events:
                fires[e.action] = fires.get(e.action, 0) + 1
            score = spec.format_score(int(res.score)) if res else "(no end)"
            print(f"{spec.id:20} {seed:>4} {score:>10} {rnd.t:>8.1f} {tm['update_ms']:>9.2f} "
                  f"{tm['draw_ms']:>8.2f} {tm['worst_ms']:>8.1f}  "
                  + " ".join(f"{k}:{v}" for k, v in sorted(fires.items())))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
