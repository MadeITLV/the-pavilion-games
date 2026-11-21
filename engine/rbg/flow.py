"""Flow: a difficulty dial that follows the player.

A game tells it about each success and failure and reads back `level`, 0 (as
gentle as the game gets) to 1 (as hard as it gets). The dial settles where the
player succeeds about `target` of the time, so a child and a regular both get
a round that is busy but fair. The engine remembers where a named player ended
and starts their next round near there.
"""
from .frames import clamp

GUEST_START = 0.30
CHILD_START = 0.15
CHILD_HEIGHT = 1.40        # metres; shorter players start gentler


def start_level(saved=None, height=None):
    if saved is not None:
        return clamp(saved * 0.85)             # a little under last time: a warm-up
    if height is not None and height < CHILD_HEIGHT:
        return CHILD_START
    return GUEST_START


class Flow:
    def __init__(self, start=GUEST_START, target=0.75, gain=0.06):
        self.start = self.level = clamp(start)
        self.target, self.gain = target, gain
        self.hits = self.misses = 0
        self.streak = 0            # successes in a row; negative: failures in a row
        self.peak = self.level

    @property
    def used(self):
        return self.hits + self.misses > 0

    @property
    def accuracy(self):
        n = self.hits + self.misses
        return self.hits / n if n else 0.0

    def _gain(self):
        n = self.hits + self.misses
        return self.gain * (2.5 if n < 6 else 1.5 if n < 14 else 1.0)    # find the player quickly

    def hit(self, weight=1.0):
        """The player managed something. Returns the new level."""
        g = self._gain()
        self.hits += 1
        self.streak = self.streak + 1 if self.streak > 0 else 1
        self.level = clamp(self.level + g * (1.0 - self.target) * weight)
        self.peak = max(self.peak, self.level)
        return self.level

    def miss(self, weight=1.0):
        """The player failed at something. Returns the new level."""
        g = self._gain()
        self.misses += 1
        self.streak = self.streak - 1 if self.streak < 0 else -1
        self.level = clamp(self.level - g * self.target * weight)
        return self.level

    def pick(self, easy, hard):
        """A value between the easy and the hard setting, by the current level."""
        return easy + (hard - easy) * self.level

    def step(self, *values):
        """One of several settings, the first for the gentlest level."""
        return values[min(len(values) - 1, int(self.level * len(values)))]
