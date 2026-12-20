"""Battle state and rules. No I/O: every outcome is an `Event` appended to `Battle.log`.

Flow: `Battle.create(...)` -> while `battle.outcome is None`: read `battle.current`, pick one of
`battle.legal_actions()`, call `battle.act(action)`. `act` resolves the action, then advances to the
next unit that can act (ticking poison/burn/regen and skipping stunned units on the way).
"""

from __future__ import annotations

import copy
import random
from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import StrEnum

from .content import CLASSES, ITEMS, SHARED, STARTING_ITEMS
from .effects import DOT, Effect, apply_effect, find
from .events import Event, EventKind
from .model import Ability, ClassDef, EffectKind, ItemDef, ItemKind, Resource, Scaling, TargetKind

MAX_ROUNDS = 40
CRIT_MULTIPLIER = 1.5
MARK_BONUS = 1.25
GUARD_FACTOR = 0.5
EVADE_BONUS = 0.30
RAGE_ON_HIT = 12
RAGE_ON_ATTACK = 10
SPELL_DEFENSE_FACTOR = 0.5  # spells ignore half of the target's defense
FATIGUE_ROUND = 15  # after this round everyone takes growing damage, so healers can't stall forever
FATIGUE_STEP = 3
WOUND_FACTOR = 0.6  # healing received while poisoned or marked
SPREAD = 0.15  # damage rolls land within +-15% of the mean


class IllegalActionError(ValueError):
    """Raised when `act` gets an action that is not in `legal_actions()`."""


class ActionKind(StrEnum):
    ABILITY = "ability"
    ITEM = "item"


@dataclass(frozen=True, slots=True)
class Action:
    kind: ActionKind
    key: str  # ability key or item kind value
    target: int | None = None  # unit index; None for self or all-enemies moves


@dataclass(frozen=True, slots=True)
class Outcome:
    winner: int | None  # team index; None is a draw (the round cap ran out)
    rounds: int


@dataclass(slots=True)
class Combatant:
    index: int
    name: str
    cls: ClassDef
    team: int
    hp: int
    mp: int
    effects: list[Effect] = field(default_factory=list)
    cooldowns: dict[str, int] = field(default_factory=dict)

    @property
    def alive(self) -> bool:
        return self.hp > 0

    @property
    def max_hp(self) -> int:
        return self.cls.stats.max_hp

    @property
    def max_mp(self) -> int:
        return self.cls.stats.max_mp

    @property
    def abilities(self) -> tuple[Ability, ...]:
        return SHARED + self.cls.abilities

    def has(self, kind: EffectKind) -> bool:
        return find(self.effects, kind) is not None

    def stat(self, scaling: Scaling) -> int:
        s = self.cls.stats
        return {Scaling.ATK: s.atk, Scaling.MAG: s.mag, Scaling.MAX_HP: s.max_hp}[scaling]

    def dodge_chance(self) -> float:
        if self.has(EffectKind.MARK) or self.has(EffectKind.STUN):
            return 0.0
        return self.cls.stats.dodge + (EVADE_BONUS if self.has(EffectKind.EVADE) else 0.0)

    def ability(self, key: str) -> Ability:
        for a in self.abilities:
            if a.key == key:
                return a
        raise KeyError(key)


def make_unit(index: int, class_key: str, team: int, name: str | None = None) -> Combatant:
    cls = CLASSES[class_key]
    mp = cls.stats.max_mp if cls.stats.start_mp is None else cls.stats.start_mp
    return Combatant(index=index, name=name or cls.name, cls=cls, team=team, hp=cls.stats.max_hp, mp=mp)


@dataclass
class Battle:
    units: list[Combatant]
    inventories: list[dict[ItemKind, int]]
    rng: random.Random
    seed: int
    max_rounds: int = MAX_ROUNDS
    round: int = 0
    order: list[int] = field(default_factory=list)
    turn_index: int = -1
    log: list[Event] = field(default_factory=list)
    outcome: Outcome | None = None

    # ---------------------------------------------------------------- setup

    @classmethod
    def create(
        cls,
        teams: Sequence[Sequence[str]],
        *,
        seed: int = 0,
        names: Sequence[Sequence[str]] | None = None,
        max_rounds: int = MAX_ROUNDS,
    ) -> Battle:
        """Two teams of class keys, e.g. `[["warrior"], ["mage"]]` or `[["rogue", "cleric"], [...]]`."""
        if len(teams) != 2 or not all(teams):
            raise ValueError("a battle needs exactly two non-empty teams")
        units: list[Combatant] = []
        for t, team in enumerate(teams):
            for i, key in enumerate(team):
                name = names[t][i] if names else None
                units.append(make_unit(len(units), key, t, name))
        _dedupe_names(units)
        battle = cls(
            units=units,
            inventories=[dict(STARTING_ITEMS), dict(STARTING_ITEMS)],
            rng=random.Random(seed),
            seed=seed,
            max_rounds=max_rounds,
        )
        battle._advance()
        return battle

    def clone(self, seed: int | None = None) -> Battle:
        """A deep copy, optionally with a fresh RNG. The AI uses this to try moves out."""
        twin = copy.deepcopy(self)
        if seed is not None:
            twin.rng = random.Random(seed)
        return twin

    # -------------------------------------------------------------- queries

    @property
    def current(self) -> Combatant:
        if self.outcome is not None or self.turn_index < 0:
            raise RuntimeError("the battle is over")
        return self.units[self.order[self.turn_index]]

    def team(self, t: int) -> list[Combatant]:
        return [u for u in self.units if u.team == t]

    def living(self, t: int) -> list[Combatant]:
        return [u for u in self.units if u.team == t and u.alive]

    def upcoming(self) -> list[Combatant]:
        """Who acts for the rest of this round, current unit first."""
        if self.outcome is not None:
            return []
        return [self.units[i] for i in self.order[self.turn_index :] if self.units[i].alive]

    def targets_for(self, actor: Combatant, kind: TargetKind) -> list[int | None]:
        if kind is TargetKind.ENEMY:
            return [u.index for u in self.living(1 - actor.team)]
        if kind is TargetKind.ALLY:
            return [u.index for u in self.living(actor.team)]
        return [None]

    def legal_actions(self) -> list[Action]:
        if self.outcome is not None:
            return []
        actor = self.current
        actions: list[Action] = []
        for ability in actor.abilities:
            if ability.cost > actor.mp or actor.cooldowns.get(ability.key, 0) > 0:
                continue
            for target in self.targets_for(actor, ability.target):
                actions.append(Action(ActionKind.ABILITY, ability.key, target))
        inventory = self.inventories[actor.team]
        for kind, item in ITEMS.items():
            if inventory.get(kind, 0) <= 0:
                continue
            for target in self.targets_for(actor, item.target):
                if self._item_useful(item, target):
                    actions.append(Action(ActionKind.ITEM, kind.value, target))
        return actions

    def why_unavailable(self, actor: Combatant, ability: Ability) -> str | None:
        """Short reason an ability is greyed out, or None if it can be used."""
        cd = actor.cooldowns.get(ability.key, 0)
        if cd > 0:
            return f"ready in {cd}"
        if ability.cost > actor.mp:
            return f"needs {ability.cost} {actor.cls.resource.value}"
        return None

    def _item_useful(self, item: ItemDef, target: int | None) -> bool:
        if target is None:
            return True
        unit = self.units[target]
        if item.kind is ItemKind.POTION:
            return unit.hp < unit.max_hp
        if item.kind is ItemKind.ETHER:
            return unit.cls.resource is Resource.MANA and unit.mp < unit.max_mp
        if item.kind is ItemKind.ANTIDOTE:
            return any(e.kind in DOT for e in unit.effects)
        return True

    # -------------------------------------------------------------- actions

    def act(self, action: Action) -> list[Event]:
        """Resolve one action for `current`, advance to the next turn, return the new events."""
        if action not in self.legal_actions():
            raise IllegalActionError(f"{action} is not legal for {self.current.name} now")
        start = len(self.log)
        actor = self.current
        if action.kind is ActionKind.ABILITY:
            self._use_ability(actor, actor.ability(action.key), action.target)
        else:
            self._use_item(actor, ITEMS[ItemKind(action.key)], action.target)
        self._check_outcome()
        if self.outcome is None:
            self._advance()
        return self.log[start:]

    def _emit(
        self,
        kind: EventKind,
        text: str,
        *,
        actor: int | None = None,
        target: int | None = None,
        amount: int = 0,
        crit: bool = False,
        absorbed: int = 0,
    ) -> None:
        self.log.append(Event(kind, text, actor, target, amount, crit, absorbed))

    def _use_ability(self, actor: Combatant, ability: Ability, target: int | None) -> None:
        actor.mp -= ability.cost
        if ability.cooldown:
            actor.cooldowns[ability.key] = ability.cooldown
        on = f" on {self.units[target].name}" if target is not None and target != actor.index else ""
        self._emit(EventKind.ACTION, f"{actor.name} uses {ability.name}{on}.", actor=actor.index, target=target)

        if ability.target is TargetKind.ALL_ENEMIES:
            targets = self.living(1 - actor.team)
        elif ability.target is TargetKind.SELF:
            targets = [actor]
        else:
            assert target is not None
            targets = [self.units[target]]

        if ability.key == "attack" and actor.cls.resource is Resource.RAGE:
            self._gain(actor, RAGE_ON_ATTACK)
        if ability.gain:
            self._gain(actor, ability.gain)

        for unit in targets:
            if not unit.alive:
                continue
            landed = True
            if ability.deals_damage:
                landed = self._strike(actor, unit, ability)
            if not landed:
                continue
            if ability.heal:
                self._heal(unit, round(ability.heal * actor.stat(ability.heal_scaling)), actor)
            if ability.cleanse:
                self._cleanse(unit)
            for spec in ability.effects:
                if unit.alive:
                    potency = round(spec.power * actor.stat(spec.scaling))
                    self._add_effect(unit, Effect(spec.kind, spec.turns, potency))

    def _use_item(self, actor: Combatant, item: ItemDef, target: int | None) -> None:
        self.inventories[actor.team][item.kind] -= 1
        on = f" on {self.units[target].name}" if target is not None and target != actor.index else ""
        self._emit(EventKind.ACTION, f"{actor.name} uses a {item.name}{on}.", actor=actor.index, target=target)
        if item.kind is ItemKind.BOMB:
            for unit in self.living(1 - actor.team):
                self._hurt(unit, item.amount, source=actor, what=item.name)
            return
        assert target is not None
        unit = self.units[target]
        if item.kind is ItemKind.POTION:
            self._heal(unit, item.amount, actor)
        elif item.kind is ItemKind.ETHER:
            before = unit.mp
            unit.mp = min(unit.max_mp, unit.mp + item.amount)
            self._emit(
                EventKind.RESOURCE,
                f"{unit.name} recovers {unit.mp - before} MP.",
                target=unit.index,
                amount=unit.mp - before,
            )
        elif item.kind is ItemKind.ANTIDOTE:
            self._cleanse(unit)
            self._heal(unit, item.amount, actor)

    # ------------------------------------------------------------ mechanics

    def expected_hit(self, actor: Combatant, target: Combatant, ability: Ability) -> float:
        """Mean damage of `ability` on `target`, before shields. Used by the AI and the UI."""
        base = ability.power * actor.stat(ability.scaling) * self._mitigation(actor, target, ability)
        crit = min(1.0, actor.cls.stats.crit + ability.crit_bonus)
        hit = 1.0 if (ability.sure_hit or not ability.dodgeable) else 1.0 - target.dodge_chance()
        return base * (1 + crit * (CRIT_MULTIPLIER - 1)) * hit

    def _mitigation(self, actor: Combatant, target: Combatant, ability: Ability) -> float:
        defense: float = target.cls.stats.defense
        if ability.scaling is Scaling.MAG:
            defense *= SPELL_DEFENSE_FACTOR
        factor = 100 / (100 + defense)
        if target.has(EffectKind.MARK):
            factor *= MARK_BONUS
        if target.has(EffectKind.GUARD):
            factor *= GUARD_FACTOR
        return factor

    def _strike(self, actor: Combatant, target: Combatant, ability: Ability) -> bool:
        """Roll dodge, crit and spread (always in that order, always all three). True if it landed."""
        dodge_roll, crit_roll, spread = self.rng.random(), self.rng.random(), self.rng.uniform(1 - SPREAD, 1 + SPREAD)
        can_dodge = ability.dodgeable and not ability.sure_hit
        if can_dodge and dodge_roll < target.dodge_chance():
            self._emit(EventKind.MISS, f"{target.name} dodges!", actor=actor.index, target=target.index)
            return False
        crit = crit_roll < actor.cls.stats.crit + ability.crit_bonus
        raw = ability.power * actor.stat(ability.scaling) * spread * self._mitigation(actor, target, ability)
        if crit:
            raw *= CRIT_MULTIPLIER
        self._hurt(target, max(1, round(raw)), source=actor, crit=crit)
        return True

    def _hurt(
        self, target: Combatant, amount: int, *, source: Combatant | None, crit: bool = False, what: str = ""
    ) -> None:
        absorbed = 0
        shield = find(target.effects, EffectKind.SHIELD)
        if shield is not None:
            absorbed = min(shield.potency, amount)
            shield.potency -= absorbed
            if shield.potency <= 0:
                target.effects.remove(shield)
                self._emit(EventKind.EFFECT_OFF, f"{target.name}'s shield breaks.", target=target.index)
        dealt = min(target.hp, amount - absorbed)
        target.hp -= dealt
        crit_txt = "Critical! " if crit else ""
        shield_txt = f" ({absorbed} absorbed)" if absorbed else ""
        by = f" from {what}" if what else ""
        self._emit(
            EventKind.DAMAGE,
            f"{crit_txt}{target.name} takes {dealt}{by}{shield_txt}.",
            actor=source.index if source else None,
            target=target.index,
            amount=dealt,
            crit=crit,
            absorbed=absorbed,
        )
        if dealt > 0 and target.cls.resource is Resource.RAGE and target.alive:
            self._gain(target, RAGE_ON_HIT)
        if not target.alive:
            target.effects.clear()
            self._emit(EventKind.DEFEAT, f"{target.name} falls.", target=target.index)

    def _heal(self, target: Combatant, amount: int, source: Combatant | None) -> None:
        if target.has(EffectKind.POISON) or target.has(EffectKind.MARK):
            amount = round(amount * WOUND_FACTOR)  # wounded: poison and marks cut healing
        healed = min(amount, target.max_hp - target.hp)
        target.hp += healed
        self._emit(
            EventKind.HEAL,
            f"{target.name} heals {healed}.",
            actor=source.index if source else None,
            target=target.index,
            amount=healed,
        )

    def _gain(self, unit: Combatant, amount: int) -> None:
        unit.mp = min(unit.max_mp, unit.mp + amount)

    def _cleanse(self, unit: Combatant) -> None:
        cured = [e for e in unit.effects if e.kind in DOT]
        for e in cured:
            unit.effects.remove(e)
            self._emit(EventKind.EFFECT_OFF, f"{unit.name} is cured of {e.kind.value}.", target=unit.index)

    def _add_effect(self, unit: Combatant, effect: Effect) -> None:
        now = apply_effect(unit.effects, effect)
        detail = f" x{now.stacks}" if now.stacks > 1 else ""
        self._emit(
            EventKind.EFFECT_ON,
            f"{unit.name}: {effect.kind.value}{detail} ({now.turns} turns).",
            target=unit.index,
            amount=now.potency,
        )

    # ---------------------------------------------------------- turn order

    def _new_round(self) -> None:
        self.round += 1
        alive = [u for u in self.units if u.alive]
        # Faster units first. Ties break on a seeded coin, not on list position, so a mirror
        # match doesn't always favour team 0.
        tiebreak = {u.index: self.rng.random() for u in alive}
        self.order = [u.index for u in sorted(alive, key=lambda u: (-u.cls.stats.speed, tiebreak[u.index]))]
        self.turn_index = -1
        names = " > ".join(self.units[i].name for i in self.order)
        self._emit(EventKind.ROUND, f"Round {self.round}: {names}")

    def _advance(self) -> None:
        """Move to the next unit that can act. Ticks effects and skips stunned units."""
        while self.outcome is None:
            self.turn_index += 1
            if self.turn_index >= len(self.order):
                if self.round >= self.max_rounds:
                    self._finish(None)
                    return
                self._new_round()
                continue
            unit = self.units[self.order[self.turn_index]]
            if not unit.alive:
                continue
            can_act = self._start_turn(unit)
            self._check_outcome()
            if can_act and self.outcome is None:
                return

    def _start_turn(self, unit: Combatant) -> bool:
        """Tick DoT/regen, regenerate mana, count down effects and cooldowns. False if the turn is lost."""
        if self.round > FATIGUE_ROUND:
            self._hurt(unit, FATIGUE_STEP * (self.round - FATIGUE_ROUND), source=None, what="fatigue")
            if not unit.alive:
                return False
        for effect in list(unit.effects):
            if effect.kind in DOT:
                self._hurt(unit, effect.potency, source=None, what=effect.kind.value)
            elif effect.kind is EffectKind.REGEN:
                self._heal(unit, effect.potency, None)
            if not unit.alive:
                return False
        if unit.cls.resource is Resource.MANA:
            self._gain(unit, unit.cls.stats.mp_regen)
        stunned = unit.has(EffectKind.STUN)
        for effect in list(unit.effects):
            effect.turns -= 1
            if effect.turns <= 0:
                unit.effects.remove(effect)
                if effect.kind not in (EffectKind.STUN, EffectKind.GUARD):
                    self._emit(EventKind.EFFECT_OFF, f"{unit.name}'s {effect.kind.value} wears off.", target=unit.index)
        for key in list(unit.cooldowns):
            unit.cooldowns[key] -= 1
            if unit.cooldowns[key] <= 0:
                del unit.cooldowns[key]
        if stunned:
            self._emit(EventKind.SKIP, f"{unit.name} is stunned and loses the turn.", target=unit.index)
            return False
        return True

    def _check_outcome(self) -> None:
        if self.outcome is not None:
            return
        alive = [bool(self.living(t)) for t in (0, 1)]
        if all(alive):
            return
        # Both sides gone at once (a bomb can't do it, but a future AoE might): that's a draw.
        self._finish(alive.index(True) if any(alive) else None)

    def _finish(self, winner: int | None) -> None:
        self.outcome = Outcome(winner=winner, rounds=self.round)
        self.turn_index = -1
        text = "Draw: the round limit ran out." if winner is None else f"Team {winner + 1} wins."
        self._emit(EventKind.OUTCOME, text)


def _dedupe_names(units: list[Combatant]) -> None:
    """Mirror matches get 'Rogue' and 'Rogue II' rather than two identical names."""
    seen: dict[str, int] = {}
    for u in units:
        n = seen.get(u.name, 0)
        seen[u.name] = n + 1
        if n:
            u.name = f"{u.name} {'I' * (n + 1)}"
