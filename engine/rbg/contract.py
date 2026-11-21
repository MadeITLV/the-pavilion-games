"""What a game plug-in sees: Game, Result and the round context."""
from dataclasses import dataclass, field
import os
import random
import pygame
from .flow import Flow
from .palette import pal
from .juice import FX


@dataclass
class Result:
    """Returned from Game.update to end a round. Higher score is better."""
    score: int
    detail: dict = field(default_factory=dict)
    title: str | None = None
    scores: list | None = None          # two players: each one's own score, [first, second]


@dataclass
class Player:
    name: str
    slot: int = 0
    best: int | None = None
    guest: bool = True
    profile_id: int | None = None
    height: float | None = None         # metres, measured when they joined
    flow: object = None                 # this player's own difficulty dial (rbg.Flow)

    @property
    def child(self):
        """True for a player under about 1.40 m."""
        return self.height is not None and self.height < 1.40


class Game:
    """Subclass this in games/<id>/game.py."""

    def start(self, ctx):
        """A round begins. Keep ctx."""

    def update(self, dt, inp):
        """One tick. Return None to go on, or a Result to end the round."""
        return None

    def draw(self, g):
        """Draw one frame: g.lo for the 8-bit world, g.sprite for HD sprites."""

    def abort(self):
        """The player left for good mid-round. Return a Result to keep the
        score so far, or None to drop the round."""
        return None


class Context:
    W, H = 320, 180

    def __init__(self, spec, players, record, seed, rng, sound, mode="1p", flow=None):
        self._spec = spec
        self.players = players
        self.record = record
        self.seed, self.rng = seed, rng
        self.mode = mode
        self.pal = pal
        self.manifest = spec.manifest
        self._sound = sound
        self._images = {}
        self.flow = flow if flow is not None else Flow()
        # effects get their own random stream so they never change the game's
        self.fx = FX(random.Random(f"fx:{seed}"))
        self._note = None           # the shell listens here for ctx.moment()

    def moment(self, label=None, strength=1.0, player=0):
        """Tell the shell that right now is worth showing again. After the round it
        replays the best moment as a slow figure: this one, or the highest jump or
        fastest hand it found itself. label: a few words for the caption, already
        in the player's language (ctx.t(...)). strength 0..1 ranks it against
        others. Changes nothing in the round."""
        if self._note is not None:
            self._note(label, strength, player)

    def t(self, key, **fields):
        return self._spec.text(key, **fields)

    def image(self, name):
        img = self._images.get(name)
        if img is None:
            path = os.path.join(self._spec.folder, "assets", name)
            if not os.path.exists(path):
                raise FileNotFoundError(f"{self._spec.id}: no asset {path}")
            img = pygame.image.load(path)
            img = img.convert_alpha() if pygame.display.get_surface() else img
            self._images[name] = img
        return img

    def sound(self, name, volume=1.0, pitch=None):
        self._sound.play(name, volume, os.path.join(self._spec.folder, "assets"), pitch)

    def combo_sound(self, n, volume=0.8):
        """A note that climbs with the nth hit of a chain."""
        self._sound.combo(n, volume)

    def music(self, mood=None, hurry=False):
        """Switch the round's loop: another mood, or hurry=True for the last stretch."""
        self._sound.music(mood or self._spec.music, self._spec.id, hurry)

    def music_stop(self, fade_ms=500):
        self._sound.music_stop(fade_ms)

    def format_score(self, n):
        return self._spec.format_score(n)
