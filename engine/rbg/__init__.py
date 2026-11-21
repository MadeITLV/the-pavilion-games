"""rbg: the retro-body games engine. Games import from here."""
from .contract import Game, Result, Player, Context
from .moves import Move
from .palette import pal
from .inputs import Event
from .flow import Flow
from .crowd import Crowd, Bystander

CONTRACT_VERSION = 2
__all__ = ["Game", "Result", "Player", "Context", "Move", "Event", "Flow", "Crowd", "Bystander", "pal", "CONTRACT_VERSION"]
