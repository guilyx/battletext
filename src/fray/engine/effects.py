"""Status effects with durations, and how a new one combines with one already there."""

from __future__ import annotations

from dataclasses import dataclass

from .model import EffectKind

POISON_MAX_STACKS = 3

# Display order and one-character icons, shared by every UI.
ICONS: dict[EffectKind, str] = {
    EffectKind.POISON: "☠",
    EffectKind.BURN: "♨",
    EffectKind.STUN: "✱",
    EffectKind.SHIELD: "◈",
    EffectKind.MARK: "◎",
    EffectKind.REGEN: "✚",
    EffectKind.GUARD: "▣",
    EffectKind.EVADE: "≋",
}

HARMFUL = frozenset({EffectKind.POISON, EffectKind.BURN, EffectKind.STUN, EffectKind.MARK})
DOT = frozenset({EffectKind.POISON, EffectKind.BURN})


@dataclass(slots=True)
class Effect:
    kind: EffectKind
    turns: int  # how many of the owner's turn starts it survives
    potency: int = 0  # damage/heal per tick, or shield points left
    stacks: int = 1

    def label(self) -> str:
        stack = f"x{self.stacks}" if self.stacks > 1 else ""
        return f"{ICONS[self.kind]}{self.kind.value}{stack} {self.turns}"


def apply_effect(effects: list[Effect], new: Effect) -> Effect:
    """Add `new` to `effects` following the stacking rules, and return the effect now in place.

    - poison stacks: each application adds its potency (up to 3 stacks) and refreshes the timer;
    - everything else refreshes: the longer duration and the stronger potency win.
    Nothing ever appears twice in the list, so a UI can show one icon per kind.
    """
    for current in effects:
        if current.kind is not new.kind:
            continue
        if new.kind is EffectKind.POISON and current.stacks < POISON_MAX_STACKS:
            current.stacks += 1
            current.potency += new.potency
        else:
            current.potency = max(current.potency, new.potency)
        current.turns = max(current.turns, new.turns)
        return current
    effects.append(new)
    return new


def find(effects: list[Effect], kind: EffectKind) -> Effect | None:
    return next((e for e in effects if e.kind is kind), None)
