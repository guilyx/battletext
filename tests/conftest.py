from __future__ import annotations

import random

from fray.engine import Battle


class FixedDice(random.Random):
    """A Random whose random() returns queued values (then 0.5), and whose uniform() returns the midpoint."""

    def __init__(self, *values: float) -> None:
        super().__init__(0)
        self.values = list(values)

    def random(self) -> float:
        return self.values.pop(0) if self.values else 0.5

    def uniform(self, a: float, b: float) -> float:
        return (a + b) / 2


def duel(a: str, b: str, seed: int = 0, max_rounds: int = 40) -> Battle:
    return Battle.create([[a], [b]], seed=seed, max_rounds=max_rounds)


def turn_to(battle: Battle, team: int) -> None:
    """Have everyone else guard until it is `team`'s turn."""
    from fray.engine import Action, ActionKind

    while battle.outcome is None and battle.current.team != team:
        battle.act(Action(ActionKind.ABILITY, "guard"))
