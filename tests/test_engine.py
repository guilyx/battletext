from __future__ import annotations

import pytest

from fray.engine import CLASSES, Action, ActionKind, Battle, EffectKind, IllegalActionError, ItemKind
from fray.engine.battle import FATIGUE_ROUND, RAGE_ON_HIT
from fray.engine.effects import Effect, apply_effect

from .conftest import FixedDice, duel, turn_to

ATTACK = Action(ActionKind.ABILITY, "attack", 1)
GUARD = Action(ActionKind.ABILITY, "guard")


def test_fastest_unit_acts_first() -> None:
    b = duel("cleric", "rogue")  # rogue speed 16 > cleric 9
    assert b.current.cls.key == "rogue"
    assert [b.units[i].cls.key for i in b.order] == ["rogue", "cleric"]


def test_speed_ties_break_on_the_seed_not_on_team() -> None:
    firsts = {duel("mage", "mage", seed=s).current.team for s in range(20)}
    assert firsts == {0, 1}


def test_same_seed_same_moves_same_log() -> None:
    def run(seed: int) -> list[str]:
        b = duel("rogue", "ranger", seed=seed)
        for _ in range(30):
            if b.outcome:
                break
            target = b.living(1 - b.current.team)[0].index
            b.act(Action(ActionKind.ABILITY, "attack", target))
        return [e.text for e in b.log]

    assert run(4) == run(4)
    assert run(4) != run(5)


def test_defense_reduces_damage() -> None:
    b = duel("ranger", "warrior")
    ranger, warrior = b.units
    mage = Battle.create([["ranger"], ["mage"]]).units[1]
    attack = ranger.ability("attack")
    assert b.expected_hit(ranger, warrior, attack) < b.expected_hit(ranger, mage, attack)


def test_spells_ignore_half_of_defense() -> None:
    b = duel("mage", "warrior")
    mage, warrior = b.units
    bolt = mage.ability("bolt")
    hit = b.expected_hit(mage, warrior, bolt)
    assert hit == pytest.approx(1.1 * 22 * 100 / (100 + warrior.cls.stats.defense / 2) * (1 + 0.08 * 0.5), rel=0.2)


def test_dodge_roll_below_dodge_chance_misses() -> None:
    b = duel("ranger", "rogue")
    turn_to(b, 0)
    b.rng = FixedDice(0.01)  # dodge roll 0.01 < rogue dodge 0.20
    events = b.act(Action(ActionKind.ABILITY, "attack", 1))
    assert any(e.kind.value == "miss" for e in events)
    assert b.units[1].hp == b.units[1].max_hp


def test_sure_hit_and_marks_cannot_be_dodged() -> None:
    b = duel("ranger", "rogue")
    turn_to(b, 0)
    b.rng = FixedDice(0.0)
    b.act(Action(ActionKind.ABILITY, "aimed", 1))
    assert b.units[1].hp < b.units[1].max_hp
    rogue = b.units[1]
    apply_effect(rogue.effects, Effect(EffectKind.MARK, 2))
    assert rogue.dodge_chance() == 0


def test_guard_halves_damage() -> None:
    b = duel("ranger", "warrior")
    ranger, warrior = b.units
    attack = ranger.ability("attack")
    before = b.expected_hit(ranger, warrior, attack)
    apply_effect(warrior.effects, Effect(EffectKind.GUARD, 1))
    assert b.expected_hit(ranger, warrior, attack) == pytest.approx(before / 2)


def test_shield_absorbs_then_breaks() -> None:
    b = duel("ranger", "mage")
    turn_to(b, 0)
    mage = b.units[1]
    apply_effect(mage.effects, Effect(EffectKind.SHIELD, 3, potency=5))
    b.rng = FixedDice(0.99, 0.99)  # no dodge, no crit
    events = b.act(Action(ActionKind.ABILITY, "aimed", 1))
    dmg = next(e for e in events if e.kind.value == "damage")
    assert dmg.absorbed == 5
    assert not mage.has(EffectKind.SHIELD)


def test_poison_stacks_to_three_burn_refreshes() -> None:
    fx: list[Effect] = []
    for _ in range(5):
        apply_effect(fx, Effect(EffectKind.POISON, 3, potency=4))
    assert len(fx) == 1
    assert fx[0].stacks == 3
    assert fx[0].potency == 12
    apply_effect(fx, Effect(EffectKind.BURN, 2, potency=5))
    apply_effect(fx, Effect(EffectKind.BURN, 3, potency=3))
    burn = fx[1]
    assert (burn.turns, burn.potency, burn.stacks) == (3, 5, 1)


def test_stun_skips_the_next_turn() -> None:
    b = duel("warrior", "cleric")  # warrior is faster
    b.units[0].mp = 100
    b.rng = FixedDice(0.99, 0.99)
    b.act(Action(ActionKind.ABILITY, "bash", 1))
    assert any(e.kind.value == "skip" for e in b.log)
    assert b.current.cls.key == "warrior"  # the cleric lost its turn


def test_cooldown_blocks_reuse() -> None:
    b = duel("warrior", "cleric")
    b.units[0].mp = 100
    b.act(Action(ActionKind.ABILITY, "bash", 1))
    legal = {a.key for a in b.legal_actions()}
    assert "bash" not in legal
    assert b.why_unavailable(b.current, b.current.ability("bash")) == "ready in 3"
    with pytest.raises(IllegalActionError):
        b.act(Action(ActionKind.ABILITY, "bash", 1))


def test_warrior_gains_rage_when_hit() -> None:
    b = duel("rogue", "warrior")
    turn_to(b, 0)
    warrior = b.units[1]
    rage = warrior.mp
    b.rng = FixedDice(0.99, 0.99)
    b.act(Action(ActionKind.ABILITY, "attack", 1))
    assert warrior.mp >= rage + RAGE_ON_HIT


def test_poison_cuts_healing() -> None:
    b = duel("cleric", "ranger")
    cleric = b.units[0]
    cleric.hp = 50
    b._heal(cleric, 20, None)
    assert cleric.hp == 70
    apply_effect(cleric.effects, Effect(EffectKind.POISON, 2, potency=3))
    b._heal(cleric, 20, None)
    assert cleric.hp == 82


def test_items_are_shared_and_consumed() -> None:
    b = Battle.create([["mage", "warrior"], ["rogue", "ranger"]], seed=1)
    turn_to(b, 0)
    actor = b.current
    potion_targets = [a for a in b.legal_actions() if a.key == "potion"]
    assert potion_targets == []  # nobody is hurt yet: potions aren't offered
    b.units[1].hp -= 60
    b.act(Action(ActionKind.ITEM, "potion", 1))
    assert b.units[1].hp == b.units[1].max_hp - 15
    assert b.inventories[actor.team][ItemKind.POTION] == 1


def test_bomb_hits_every_enemy() -> None:
    b = Battle.create([["mage", "cleric"], ["rogue", "ranger"]], seed=2)
    turn_to(b, 0)
    b.act(Action(ActionKind.ITEM, "bomb"))
    assert [u.max_hp - u.hp for u in b.team(1)] == [30, 30]


def test_fatigue_hurts_late_rounds() -> None:
    b = duel("cleric", "cleric", max_rounds=40)
    while b.round <= FATIGUE_ROUND and b.outcome is None:
        b.act(GUARD)
    assert any("fatigue" in e.text for e in b.log)


def test_class_roster() -> None:
    assert set(CLASSES) == {"warrior", "mage", "rogue", "cleric", "ranger"}
    for cls in CLASSES.values():
        assert 3 <= len(cls.abilities) <= 4
