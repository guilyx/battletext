"""Static game data types: stats, abilities, classes, items.

Everything here is frozen. Battle state that changes lives in `battle.py`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class Resource(StrEnum):
    """What an ability costs. Warriors build rage; everyone else spends mana."""

    MANA = "MP"
    RAGE = "Rage"


class Scaling(StrEnum):
    """Which stat an ability's power multiplies."""

    ATK = "atk"
    MAG = "mag"
    MAX_HP = "max_hp"


class TargetKind(StrEnum):
    ENEMY = "enemy"
    ALLY = "ally"  # any living ally, including yourself
    SELF = "self"
    ALL_ENEMIES = "all_enemies"


class EffectKind(StrEnum):
    POISON = "poison"  # damage at turn start, stacks up to 3
    BURN = "burn"  # damage at turn start, refreshes
    STUN = "stun"  # lose your next turn
    SHIELD = "shield"  # absorbs damage
    MARK = "mark"  # +25% damage taken, can't dodge
    REGEN = "regen"  # heal at turn start
    GUARD = "guard"  # -50% damage taken until your next turn
    EVADE = "evade"  # +30% dodge


@dataclass(frozen=True, slots=True)
class Stats:
    max_hp: int
    max_mp: int
    atk: int
    mag: int
    defense: int
    speed: int
    dodge: float  # chance in [0, 1)
    crit: float  # chance in [0, 1)
    mp_regen: int = 0  # mana gained at the start of each of your turns
    start_mp: int | None = None  # None = start full


@dataclass(frozen=True, slots=True)
class EffectSpec:
    """An effect an ability applies. Potency = power x the caster's `scaling` stat."""

    kind: EffectKind
    turns: int
    power: float = 0.0
    scaling: Scaling = Scaling.MAG


@dataclass(frozen=True, slots=True)
class Ability:
    key: str
    name: str
    blurb: str
    target: TargetKind
    cost: int = 0
    cooldown: int = 0
    power: float = 0.0  # damage multiplier; 0 = no damage
    heal: float = 0.0  # heal multiplier; 0 = no heal
    scaling: Scaling = Scaling.ATK
    heal_scaling: Scaling = Scaling.MAG
    dodgeable: bool = True  # physical hits can be dodged, spells can't
    sure_hit: bool = False
    crit_bonus: float = 0.0
    cleanse: bool = False  # removes poison and burn from the target
    gain: int = 0  # resource gained by the user
    effects: tuple[EffectSpec, ...] = ()

    @property
    def deals_damage(self) -> bool:
        return self.power > 0


@dataclass(frozen=True, slots=True)
class ClassDef:
    key: str
    name: str
    glyph: str
    role: str
    resource: Resource
    stats: Stats
    abilities: tuple[Ability, ...] = field(default_factory=tuple)


class ItemKind(StrEnum):
    POTION = "potion"
    ETHER = "ether"
    BOMB = "bomb"
    ANTIDOTE = "antidote"


@dataclass(frozen=True, slots=True)
class ItemDef:
    kind: ItemKind
    name: str
    blurb: str
    target: TargetKind
    amount: int
