"""The battle log. The engine never prints: it appends events, and a UI decides how they look."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class EventKind(StrEnum):
    ROUND = "round"
    ACTION = "action"
    DAMAGE = "damage"
    MISS = "miss"
    HEAL = "heal"
    RESOURCE = "resource"
    EFFECT_ON = "effect_on"
    EFFECT_OFF = "effect_off"
    TICK = "tick"
    SKIP = "skip"
    DEFEAT = "defeat"
    OUTCOME = "outcome"


@dataclass(frozen=True, slots=True)
class Event:
    kind: EventKind
    text: str
    actor: int | None = None
    target: int | None = None
    amount: int = 0
    crit: bool = False
    absorbed: int = 0
