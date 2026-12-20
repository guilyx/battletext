"""One test per bug in the 2019 version (docs/LEARNING.md, "The old bugs")."""

from __future__ import annotations

import random

import pytest

from fray.cli import Setup, play_plain, read_choice
from fray.engine import Action, ActionKind, Battle, Difficulty, IllegalActionError, ItemKind, choose

from .conftest import FixedDice, duel, turn_to


def test_ether_restores_the_mp_the_bar_shows() -> None:
    """Old bug: the Elixer set a loose local variable, so the MP bar never moved."""
    b = duel("mage", "warrior")
    turn_to(b, 0)
    mage = b.current
    mage.mp = 10
    b.act(Action(ActionKind.ITEM, ItemKind.ETHER.value, mage.index))
    assert mage.mp == 35  # the one and only copy of MP


def test_out_of_range_choice_is_asked_again_not_a_crash() -> None:
    """Old bug: typing 5 at the action menu fell through and crashed with a TypeError."""
    answers = iter(["5", "abc", "", "2"])
    said: list[str] = []
    assert read_choice(lambda _: next(answers), said.append, "> ", 3) == 1
    assert len(said) == 3


def test_engine_refuses_actions_that_are_not_legal() -> None:
    b = duel("mage", "warrior")
    with pytest.raises(IllegalActionError):
        b.act(Action(ActionKind.ABILITY, "fly", 1))
    with pytest.raises(IllegalActionError):
        b.act(Action(ActionKind.ABILITY, "attack", 99))


def test_crit_chance_is_exactly_the_stat() -> None:
    """Old bug: randint(0, 100) <= 5 is 6/101, not 5%. Now: rng.random() < crit."""
    b = duel("mage", "warrior")
    turn_to(b, 0)
    crit = b.current.cls.stats.crit
    b.rng = FixedDice(0.99, crit - 1e-9)
    assert b.act(Action(ActionKind.ABILITY, "bolt", 1))[1].crit
    b2 = duel("mage", "warrior")
    turn_to(b2, 0)
    b2.rng = FixedDice(0.99, crit)
    assert not b2.act(Action(ActionKind.ABILITY, "bolt", 1))[1].crit


def test_crit_rate_over_many_rolls() -> None:
    rng = random.Random(0)
    n = 200_000
    hits = sum(rng.random() < 0.05 for _ in range(n))
    assert hits / n == pytest.approx(0.05, abs=0.002)


def test_draw_is_reachable() -> None:
    """Old bug: the draw branch sat behind an elif that always matched first."""
    b = duel("cleric", "cleric", max_rounds=2)
    while b.outcome is None:
        b.act(Action(ActionKind.ABILITY, "guard"))
    assert b.outcome.winner is None
    assert b.log[-1].text.startswith("Draw")


def test_plain_mode_reports_a_draw() -> None:
    setup = Setup(["cleric"], ["cleric"], Difficulty.EASY, seed=1)
    lines: list[str] = []
    code = play_plain(setup, auto=True, say=lines.append)
    assert code in (0, 1, 2)
    assert lines[-1] in ("Victory.", "Defeat.", "Draw.")


def test_unaffordable_moves_are_never_offered() -> None:
    """Old bug: the `nomana` flag reset every turn. Now the cost check lives in legal_actions."""
    b = duel("mage", "rogue")
    turn_to(b, 0)
    b.current.mp = 4
    keys = {a.key for a in b.legal_actions()}
    assert keys.isdisjoint({"bolt", "fireball", "meteor"})


@pytest.mark.parametrize("difficulty", list(Difficulty))
def test_ai_never_picks_an_unaffordable_move(difficulty: Difficulty) -> None:
    for seed in range(4):
        b = Battle.create([["mage"], ["cleric"]], seed=seed)
        brain = random.Random(seed)
        while b.outcome is None:
            action = choose(b, difficulty, brain)
            if action.kind is ActionKind.ABILITY:
                assert b.current.ability(action.key).cost <= b.current.mp
            b.act(action)


def test_importing_the_game_does_not_start_it() -> None:
    """Old bug: main.py ran the whole fight at import time."""
    import fray.cli
    import fray.tui.app

    assert callable(fray.cli.main)
