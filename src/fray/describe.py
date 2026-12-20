"""Words for things, shared by the TUI and the plain CLI."""

from __future__ import annotations

from .engine import ITEMS, Ability, Action, ActionKind, Battle, Combatant, ItemKind, Resource, TargetKind
from .engine.effects import ICONS


def action_name(battle: Battle, action: Action) -> str:
    actor = battle.current
    is_item = action.kind is ActionKind.ITEM
    name = ITEMS[ItemKind(action.key)].name if is_item else actor.ability(action.key).name
    if action.target is None or action.target == actor.index:
        return name
    return f"{name} → {battle.units[action.target].name}"


def cost_text(unit: Combatant, ability: Ability) -> str:
    if ability.cost:
        return f"{ability.cost} {unit.cls.resource.value}"
    if ability.gain:
        return f"+{ability.gain} {unit.cls.resource.value}"
    return "free"


def needs_target(kind: TargetKind) -> bool:
    return kind in (TargetKind.ENEMY, TargetKind.ALLY)


def effects_text(unit: Combatant) -> str:
    return " ".join(f"{ICONS[e.kind]}{e.turns}" for e in unit.effects)


def resource_text(unit: Combatant) -> str:
    label = "Rage" if unit.cls.resource is Resource.RAGE else "MP"
    return f"{label} {unit.mp}/{unit.max_mp}"


def unit_line(unit: Combatant) -> str:
    if not unit.alive:
        return f"{unit.name:<12} down"
    fx = effects_text(unit)
    return f"{unit.name:<12} HP {unit.hp:>3}/{unit.max_hp:<3} {resource_text(unit):<12} {fx}".rstrip()
