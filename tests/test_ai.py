from __future__ import annotations

import random

import pytest

from fray.engine import Action, ActionKind, Battle, Difficulty, choose, evaluate, greedy

from .conftest import duel, turn_to


@pytest.mark.parametrize("difficulty", list(Difficulty))
def test_every_difficulty_returns_a_legal_action(difficulty: Difficulty) -> None:
    b = Battle.create([["rogue", "cleric"], ["mage", "ranger"]], seed=3)
    for _ in range(6):
        if b.outcome:
            break
        action = choose(b, difficulty, random.Random(0))
        assert action in b.legal_actions()
        b.act(action)


def test_ai_does_not_touch_the_battle_dice() -> None:
    b = duel("cleric", "mage", seed=9)
    state = b.rng.getstate()
    choose(b, Difficulty.HARD, random.Random(1))
    assert b.rng.getstate() == state


def test_greedy_takes_the_kill() -> None:
    b = Battle.create([["ranger"], ["mage", "warrior"]], seed=0)
    turn_to(b, 0)
    b.units[1].hp = 5  # the mage is one hit from dead
    b.inventories[0].clear()  # no bomb shortcut
    action = greedy(b, random.Random(0))
    assert action.target == 1 or action.key == "volley"  # a volley also finishes the mage
    assert action.key != "mark"


def test_greedy_heals_a_dying_ally() -> None:
    b = Battle.create([["cleric", "warrior"], ["rogue", "rogue"]], seed=0)
    turn_to(b, 0)
    while b.current.cls.key != "cleric":
        b.act(Action(ActionKind.ABILITY, "guard"))
        turn_to(b, 0)
    b.units[1].hp = 20
    action = greedy(b, random.Random(0))
    assert action.target == 1
    assert action.key in {"mend", "renew", "bulwark", "potion"}


def test_evaluate_is_zero_sum() -> None:
    b = Battle.create([["mage"], ["ranger"]], seed=0)
    b.units[1].hp -= 40
    assert evaluate(b, 0) == pytest.approx(-evaluate(b, 1))
    assert evaluate(b, 0) > 0


def win_rate(strong: Difficulty, weak: Difficulty, games: int) -> float:
    wins = 0.0
    pairs = [("warrior", "mage"), ("rogue", "cleric"), ("ranger", "warrior"), ("mage", "rogue")]
    for seed in range(games):
        a, b = pairs[seed % len(pairs)]
        if seed % 2:
            a, b = b, a
        battle = Battle.create([[a], [b]], seed=seed)
        brains = {0: (strong, random.Random(seed)), 1: (weak, random.Random(seed + 1))}
        while battle.outcome is None:
            difficulty, rng = brains[battle.current.team]
            battle.act(choose(battle, difficulty, rng))
        wins += 0.5 if battle.outcome.winner is None else float(battle.outcome.winner == 0)
    return wins / games


def test_normal_beats_easy() -> None:
    assert win_rate(Difficulty.NORMAL, Difficulty.EASY, 40) >= 0.7


def test_hard_beats_easy() -> None:
    assert win_rate(Difficulty.HARD, Difficulty.EASY, 16) >= 0.7
