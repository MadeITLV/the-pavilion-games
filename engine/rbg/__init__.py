"""rbg: the retro-body games engine. Games import from here."""
from .contract import Game, Result, Player, Context
from .moves import Move
from .palette import pal
from .inputs import Event

CONTRACT_VERSION = 1
__all__ = ["Game", "Result", "Player", "Context", "Move", "Event", "pal", "CONTRACT_VERSION"]
