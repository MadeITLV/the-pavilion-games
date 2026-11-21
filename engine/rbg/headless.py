"""Run locks, moves and whole rounds with no window and no clock.

The tuning tools and the bot in engine/tools use this, and so can a game's own
tests: a round here is the same code path as on the cabinet, only as fast as
the computer goes.
"""
import os
import random
import time

from .contract import Context, Player, Result
from .crowd import Crowd
from .flow import Flow
from .inputs import PlayerInput
from .lock import PlayerLock, ACTIVE

TICK = 1 / 60


def headless_display():
    """pygame needs a display before images can be loaded. Make a hidden one."""
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    import pygame
    if not pygame.display.get_init() or pygame.display.get_surface() is None:
        pygame.display.init()
        pygame.display.set_mode((320, 180))
    return pygame


class NoSound:
    """Stands in for rbg.sound.Sound. Counts what was asked for."""

    def __init__(self):
        self.played = {}

    def play(self, name, *a, **k):
        self.played[name] = self.played.get(name, 0) + 1

    def __getattr__(self, name):            # combo, music, music_stop, ...
        return lambda *a, **k: None


def follow(frames, auto=True, lock=None):
    """Lock onto a player in a stream of BodiesFrames, as the app does.
    Yields (bodies frame, player frame or None, lock). auto=True registers the
    first complete body in the zone without the hands-up pose."""
    lock = lock or PlayerLock(0, auto=auto)
    for bf in frames:
        pf = lock.update(bf)
        lock.events.clear()
        yield bf, pf, lock


class Round:
    """One round of one game, stepped by hand.

        r = Round(spec, seed=3)
        res = r.run(source, seconds=120)        # a Result, or None if time ran out
    """

    def __init__(self, spec, seed=1, player=None, flow=None, draw=True, scale=1, tape=False):
        self.pygame = headless_display()
        self.spec = spec
        self.seed = seed
        self.sound = NoSound()
        self.player = player or Player("BOTS", 0, None, True, None)
        self.flow = self.player.flow = flow or Flow()
        self.want_tape, self.tape = tape, None
        self.ctx = Context(spec, [self.player], None, seed, random.Random(seed), self.sound,
                           flow=self.flow)
        self.inp = PlayerInput(spec.actions())
        self.crowd = self.inp.crowd = Crowd()
        self.lock = PlayerLock(0, auto=True)
        self.g = None
        if draw:
            from .render import G
            self.g = G(scale)
        self.game = spec.load()()
        self.game.start(self.ctx)
        self.t = 0.0                # round time, pauses excluded
        self.now = 0.0
        self.result = None
        self.events = []            # (round time, Event) for every fire
        self.update_s = self.draw_s = 0.0
        self.worst_s = 0.0
        self.ticks = 0
        self._held = []

    def tick(self, bodies_frames, dt=TICK):
        """One screen frame. bodies_frames: the camera frames that arrived in it."""
        self.now += dt
        frames = []
        for bf in bodies_frames:
            pf = self.lock.update(bf)
            if pf is not None:
                frames.append(pf)
            self.crowd.feed(bf, (self.lock.track_id,) if self.lock.track_id is not None else ())
        self.lock.events.clear()
        self.crowd.tick(dt)
        if self.lock.base is None:
            return None                          # nobody registered yet
        paused = self.lock.state != ACTIVE and self.spec.on_lost == "pause"
        t0 = time.perf_counter()
        fx = self.ctx.fx
        if not paused and self.result is None:
            self.t += dt
            if self.want_tape:
                if self.tape is None:
                    from .demo import Tape
                    self.tape = Tape(self.spec, self.seed, "1p", [self.player], [self.lock.base],
                                     self.flow, None)
                self.tape.tick(dt, [frames], self.crowd)
            fx.update(dt)
            if fx.frozen:
                self._held += frames
            else:
                self.inp.tick(dt, self._held + frames)
                self._held = []
                self.events += [(self.t, e) for e in self.inp.events]
                res = self.game.update(dt, self.inp)
                if res is not None:
                    if not isinstance(res, Result):
                        raise TypeError("update must return None or rbg.Result")
                    self.result = res
        t1 = time.perf_counter()
        if self.g is not None:
            self.g.begin()
            self.game.draw(self.g)
            fx.draw(self.g)
        t2 = time.perf_counter()
        self.update_s += t1 - t0
        self.draw_s += t2 - t1
        self.worst_s = max(self.worst_s, t2 - t0)
        self.ticks += 1
        return self.result

    def run(self, source, seconds=180.0, on_tick=None):
        """Feed a Source (keyboard puppet, replay) until the round ends or the
        time is up. on_tick(round) is called before every frame, for a bot."""
        while self.now < seconds and self.result is None:
            if on_tick:
                on_tick(self)
            source.hint(self.lock.state)
            self.tick(source.poll(self.now + TICK))
        return self.result

    def timing(self):
        n = max(1, self.ticks)
        return {"update_ms": 1000 * self.update_s / n, "draw_ms": 1000 * self.draw_s / n,
                "worst_ms": 1000 * self.worst_s}
