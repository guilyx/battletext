"""Invariants that must hold for any seed, any classes, any legal moves."""

from __future__ import annotations

import random

from hypothesis import given, settings
from hypothesis import strategies as st

from fray.engine import CLASSES, MAX_ROUNDS, Battle, EffectKind
from fray.engine.effects import Effect, apply_effect

classes = st.sampled_from(sorted(CLASSES))
team = st.lists(classes, min_size=1, max_size=2)


def check(b: Battle) -> None:
    for u in b.units:
        assert 0 <= u.hp <= u.max_hp
        assert 0 <= u.mp <= u.max_mp
        kinds = [e.kind for e in u.effects]
        assert len(kinds) == len(set(kinds)), "one effect per kind"
        assert all(e.turns > 0 for e in u.effects)
        if not u.alive:
            assert u.effects == []


@settings(max_examples=60, deadline=None)
@given(a=team, b=team, seed=st.integers(0, 2**32 - 1))
def test_random_play_keeps_invariants_and_terminates(a: list[str], b: list[str], seed: int) -> None:
    battle = Battle.create([a, b], seed=seed)
    moves = random.Random(seed)
    acts = 0
    while battle.outcome is None:
        check(battle)
        battle.act(moves.choice(battle.legal_actions()))
        acts += 1
        assert acts <= MAX_ROUNDS * 4
    check(battle)
    assert battle.outcome.rounds <= MAX_ROUNDS
    if battle.outcome.winner is not None:
        assert battle.living(battle.outcome.winner)
        assert not battle.living(1 - battle.outcome.winner)


@settings(max_examples=60, deadline=None)
@given(
    kind=st.sampled_from(list(EffectKind)),
    turns=st.integers(1, 5),
    seed=st.integers(0, 1000),
)
def test_effects_expire_after_their_turns(kind: EffectKind, turns: int, seed: int) -> None:
    battle = Battle.create([["warrior"], ["warrior"]], seed=seed, max_rounds=40)
    unit = battle.units[0]
    unit.effects.clear()
    apply_effect(unit.effects, Effect(kind, turns, potency=1))
    for _ in range(turns):
        battle._start_turn(unit)
    assert not unit.has(kind)


@given(stack=st.lists(st.tuples(st.sampled_from(list(EffectKind)), st.integers(1, 5), st.integers(0, 20))))
def test_stacking_never_duplicates_and_never_shortens(stack: list[tuple[EffectKind, int, int]]) -> None:
    fx: list[Effect] = []
    longest: dict[EffectKind, int] = {}
    for kind, turns, potency in stack:
        apply_effect(fx, Effect(kind, turns, potency))
        longest[kind] = max(longest.get(kind, 0), turns)
    assert len({e.kind for e in fx}) == len(fx)
    for e in fx:
        assert e.turns == longest[e.kind]
        assert 1 <= e.stacks <= 3
