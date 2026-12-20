"""Pure game engine: data, rules, AI. No printing, no input, no terminal."""

from .ai import Difficulty, choose, evaluate, greedy, lookahead, score
from .battle import MAX_ROUNDS, Action, ActionKind, Battle, Combatant, IllegalActionError, Outcome
from .content import CLASSES, ITEMS, SHARED, STARTING_ITEMS
from .effects import ICONS, Effect, apply_effect
from .events import Event, EventKind
from .model import Ability, ClassDef, EffectKind, ItemKind, Resource, Scaling, Stats, TargetKind

__all__ = [
    "CLASSES",
    "ICONS",
    "ITEMS",
    "MAX_ROUNDS",
    "SHARED",
    "STARTING_ITEMS",
    "Ability",
    "Action",
    "ActionKind",
    "Battle",
    "ClassDef",
    "Combatant",
    "Difficulty",
    "Effect",
    "EffectKind",
    "Event",
    "EventKind",
    "IllegalActionError",
    "ItemKind",
    "Outcome",
    "Resource",
    "Scaling",
    "Stats",
    "TargetKind",
    "apply_effect",
    "choose",
    "evaluate",
    "greedy",
    "lookahead",
    "score",
]
