"""Enemy AI at three difficulties.

- easy: a random legal action.
- normal: greedy. Score every legal action with a hand-written heuristic, take the best.
- hard: one-ply expectimax. Try every action on copies of the battle with several dice rolls,
  let everyone else answer with the greedy policy until it is this unit's turn again, then
  average a static evaluation of the position.

All three take their own `random.Random`, so they never disturb the battle's dice.
"""

from __future__ import annotations

import random
from collections.abc import Callable
from enum import StrEnum

from .battle import Action, ActionKind, Battle, Combatant
from .content import ITEMS
from .effects import DOT, find
from .model import Ability, EffectKind, ItemKind, Resource, TargetKind


class Difficulty(StrEnum):
    EASY = "easy"
    NORMAL = "normal"
    HARD = "hard"


Policy = Callable[[Battle], Action]

KILL_BONUS = 35.0
HARD_SAMPLES = 4


def choose(battle: Battle, difficulty: Difficulty, rng: random.Random) -> Action:
    actions = battle.legal_actions()
    if not actions:
        raise RuntimeError("no legal action: the battle is over")
    if difficulty is Difficulty.EASY:
        return rng.choice(actions)
    if difficulty is Difficulty.NORMAL:
        return greedy(battle, rng)
    return lookahead(battle, rng)


# ------------------------------------------------------------------ greedy


def greedy(battle: Battle, rng: random.Random) -> Action:
    actions = battle.legal_actions()
    scored = [(score(battle, a) + rng.random() * 0.01, a) for a in actions]  # tiny jitter breaks ties
    return max(scored, key=lambda pair: pair[0])[1]


def threat(battle: Battle, unit: Combatant) -> float:
    """Roughly how much damage `unit` does per turn: its best affordable hit on a neutral target."""
    best = 0.0
    for ability in unit.abilities:
        if ability.deals_damage and ability.cost <= max(unit.mp, 0):
            best = max(best, ability.power * unit.stat(ability.scaling) * 0.8)
    return best


def score(battle: Battle, action: Action) -> float:
    actor = battle.current
    if action.kind is ActionKind.ITEM:
        return _score_item(battle, actor, ItemKind(action.key), action.target)
    ability = actor.ability(action.key)
    if ability.target is TargetKind.ALL_ENEMIES:
        targets = battle.living(1 - actor.team)
    elif ability.target is TargetKind.SELF:
        targets = [actor]
    else:
        assert action.target is not None
        targets = [battle.units[action.target]]
    total = sum(_score_on(battle, actor, ability, t) for t in targets)
    # Spending resource has a cost, so cheap moves win ties. Rage is cheaper: it refills on hits.
    weight = 0.15 if actor.cls.resource is Resource.RAGE else 0.35
    total -= ability.cost * weight
    total += ability.gain * 0.3 * (1 - actor.mp / max(1, actor.max_mp))
    return total


def _score_on(battle: Battle, actor: Combatant, ability: Ability, target: Combatant) -> float:
    """Value in "percent of the target's max HP", so 20 damage on a mage beats 20 healing on a warrior."""
    value = 0.0
    bonus = 0.0
    if ability.deals_damage:
        dmg = battle.expected_hit(actor, target, ability)
        shield = find(target.effects, EffectKind.SHIELD)
        left = target.hp + (shield.potency if shield else 0)
        value += min(dmg, left)
        if dmg >= left:
            bonus += KILL_BONUS
        bonus += (1 - target.hp / target.max_hp) * 4  # focus the wounded
    if ability.heal:
        heal = ability.heal * actor.stat(ability.heal_scaling)
        missing = target.max_hp - target.hp
        urgency = 1.5 if target.hp < 0.4 * target.max_hp else 0.8
        value += min(heal, missing) * urgency
    if ability.cleanse:
        value += sum(e.potency * e.turns for e in target.effects if e.kind in DOT)
    for spec in ability.effects:
        potency = spec.power * actor.stat(spec.scaling)
        value += _effect_value(battle, actor, target, spec.kind, spec.turns, potency)
    return value * 100 / target.max_hp + bonus


def _effect_value(
    battle: Battle, actor: Combatant, target: Combatant, kind: EffectKind, turns: int, potency: float
) -> float:
    existing = find(target.effects, kind)
    if kind in DOT:
        if kind is EffectKind.BURN and existing and existing.turns >= turns:
            return 0.0
        return potency * turns * 0.8
    if kind is EffectKind.STUN:
        return 0.0 if existing else threat(battle, target) * 1.1
    if kind is EffectKind.MARK:
        if existing and existing.turns > 1:
            return 0.0
        team_threat = sum(threat(battle, u) for u in battle.living(actor.team))
        return team_threat * 0.25 * turns * 0.7
    incoming = sum(threat(battle, u) for u in battle.living(1 - target.team))
    if kind is EffectKind.SHIELD:
        if existing and existing.potency >= potency * 0.5:
            return 0.0
        hurt = 1 - target.hp / target.max_hp
        return min(potency, incoming * turns) * (0.4 + hurt)
    if kind is EffectKind.REGEN:
        if existing:
            return 0.0
        missing = target.max_hp - target.hp
        return min(potency * turns, missing) * 0.8
    if kind is EffectKind.GUARD:
        hurt = 1 - target.hp / target.max_hp
        return incoming * 0.5 * (0.3 + hurt)
    if kind is EffectKind.EVADE:
        if existing:
            return 0.0
        return incoming * 0.3 * turns * 0.8
    return 0.0


def _score_item(battle: Battle, actor: Combatant, kind: ItemKind, target: int | None) -> float:
    item = ITEMS[kind]
    if kind is ItemKind.BOMB:
        enemies = battle.living(1 - actor.team)
        value = sum(min(item.amount, u.hp) + (KILL_BONUS if item.amount >= u.hp else 0) for u in enemies)
        return value - 12  # items are scarce: keep them unless they pay off
    assert target is not None
    unit = battle.units[target]
    if kind is ItemKind.POTION:
        missing = unit.max_hp - unit.hp
        urgent = unit.hp < 0.35 * unit.max_hp
        return min(item.amount, missing) * (1.5 if urgent else 0.5) - 12
    if kind is ItemKind.ETHER:
        cheapest = min((a.cost for a in unit.cls.abilities), default=0)
        starving = unit.mp < cheapest
        return min(item.amount, unit.max_mp - unit.mp) * (1.2 if starving else 0.3) - 8
    # antidote
    dot = sum(e.potency * e.turns for e in unit.effects if e.kind in DOT)
    return dot + min(item.amount, unit.max_hp - unit.hp) * 0.5 - 10


# ---------------------------------------------------------------- lookahead


def evaluate(battle: Battle, team: int) -> float:
    """Static evaluation from `team`'s side: HP share, bodies standing, lingering effects."""
    if battle.outcome is not None:
        if battle.outcome.winner is None:
            return 0.0
        return 1000.0 if battle.outcome.winner == team else -1000.0

    def side(t: int) -> float:
        total = 0.0
        for u in battle.team(t):
            if not u.alive:
                continue
            total += 100 * u.hp / u.max_hp + 40
            shield = find(u.effects, EffectKind.SHIELD)
            if shield:
                total += 40 * shield.potency / u.max_hp
            for e in u.effects:
                if e.kind in DOT:
                    total -= 80 * e.potency * e.turns / u.max_hp
                elif e.kind is EffectKind.REGEN:
                    total += 60 * e.potency * e.turns / u.max_hp
                elif e.kind is EffectKind.STUN:
                    total -= 15
                elif e.kind is EffectKind.MARK:
                    total -= 4 * e.turns
            total += 6 * u.mp / max(1, u.max_mp)
        items = sum(battle.inventories[t].values())
        return total + 2 * items

    return side(team) - side(1 - team)


def lookahead(battle: Battle, rng: random.Random, samples: int = HARD_SAMPLES) -> Action:
    actor = battle.current
    best: tuple[float, Action] | None = None
    seeds = [rng.getrandbits(32) for _ in range(samples)]
    for action in battle.legal_actions():
        total = 0.0
        for seed in seeds:  # common random numbers: every action faces the same dice
            twin = battle.clone(seed)
            twin.act(action)
            reply_rng = random.Random(seed ^ 0x5EED)
            steps = 0
            while twin.outcome is None and twin.current.index != actor.index and steps < 12:
                twin.act(greedy(twin, reply_rng))
                steps += 1
            total += evaluate(twin, actor.team)
        value = total / samples + score(battle, action) * 0.05  # heuristic breaks near-ties
        if best is None or value > best[0]:
            best = (value, action)
    assert best is not None
    return best[1]
