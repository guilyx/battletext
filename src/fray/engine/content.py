"""The five classes, the shared moves and the items. Tuned with `python -m fray.balance`."""

from __future__ import annotations

from types import MappingProxyType

from .model import (
    Ability,
    ClassDef,
    EffectKind,
    EffectSpec,
    ItemDef,
    ItemKind,
    Resource,
    Scaling,
    Stats,
    TargetKind,
)

ATTACK = Ability(
    key="attack",
    name="Attack",
    blurb="A plain hit. Free. Warriors gain 10 rage.",
    target=TargetKind.ENEMY,
    power=1.0,
)

GUARD = Ability(
    key="guard",
    name="Guard",
    blurb="Halve damage taken until your next turn. Recover 8 MP or rage.",
    target=TargetKind.SELF,
    gain=8,
    effects=(EffectSpec(EffectKind.GUARD, turns=1),),
)

SHARED: tuple[Ability, ...] = (ATTACK, GUARD)

WARRIOR = ClassDef(
    key="warrior",
    name="Warrior",
    glyph="⚔",
    role="Tough frontliner. No mana: builds rage when hit.",
    resource=Resource.RAGE,
    stats=Stats(max_hp=158, max_mp=100, atk=19, mag=0, defense=13, speed=10, dodge=0.05, crit=0.08, start_mp=10),
    abilities=(
        Ability(
            key="cleave",
            name="Cleave",
            blurb="Hit every enemy for 0.8x ATK.",
            target=TargetKind.ALL_ENEMIES,
            cost=25,
            power=0.8,
        ),
        Ability(
            key="bash",
            name="Shield Bash",
            blurb="0.9x ATK and stun for 1 turn. Can't be dodged.",
            target=TargetKind.ENEMY,
            cost=30,
            cooldown=4,
            power=0.9,
            dodgeable=False,
            effects=(EffectSpec(EffectKind.STUN, turns=1),),
        ),
        Ability(
            key="second_wind",
            name="Second Wind",
            blurb="Heal 20% of max HP and guard.",
            target=TargetKind.SELF,
            cost=40,
            cooldown=5,
            heal=0.2,
            heal_scaling=Scaling.MAX_HP,
            effects=(EffectSpec(EffectKind.GUARD, turns=1),),
        ),
    ),
)

MAGE = ClassDef(
    key="mage",
    name="Mage",
    glyph="✦",
    role="Glass cannon. Big spells, burns, low HP.",
    resource=Resource.MANA,
    stats=Stats(max_hp=104, max_mp=60, atk=8, mag=22, defense=10, speed=12, dodge=0.05, crit=0.08, mp_regen=4),
    abilities=(
        Ability(
            key="bolt",
            name="Arcane Bolt",
            blurb="1.1x MAG. Can't be dodged.",
            target=TargetKind.ENEMY,
            cost=5,
            power=1.1,
            scaling=Scaling.MAG,
            dodgeable=False,
        ),
        Ability(
            key="fireball",
            name="Fireball",
            blurb="1.3x MAG and burn for 3 turns.",
            target=TargetKind.ENEMY,
            cost=14,
            power=1.3,
            scaling=Scaling.MAG,
            dodgeable=False,
            effects=(EffectSpec(EffectKind.BURN, turns=3, power=0.2),),
        ),
        Ability(
            key="meteor",
            name="Meteor",
            blurb="1.0x MAG to every enemy and burn for 2 turns.",
            target=TargetKind.ALL_ENEMIES,
            cost=22,
            cooldown=3,
            power=1.0,
            scaling=Scaling.MAG,
            dodgeable=False,
            effects=(EffectSpec(EffectKind.BURN, turns=2, power=0.2),),
        ),
    ),
)

ROGUE = ClassDef(
    key="rogue",
    name="Rogue",
    glyph="◆",
    role="Fast and slippery. Dodges, crits, poison.",
    resource=Resource.MANA,
    stats=Stats(max_hp=93, max_mp=40, atk=16, mag=0, defense=12, speed=16, dodge=0.20, crit=0.15, mp_regen=3),
    abilities=(
        Ability(
            key="envenom",
            name="Envenom",
            blurb="0.8x ATK and poison for 3 turns. Stacks to 3. Poisoned targets heal less.",
            target=TargetKind.ENEMY,
            cost=6,
            power=0.8,
            effects=(EffectSpec(EffectKind.POISON, turns=3, power=0.3, scaling=Scaling.ATK),),
        ),
        Ability(
            key="backstab",
            name="Backstab",
            blurb="1.3x ATK with +35% crit chance.",
            target=TargetKind.ENEMY,
            cost=10,
            power=1.3,
            crit_bonus=0.35,
        ),
        Ability(
            key="smoke",
            name="Smoke Bomb",
            blurb="+30% dodge for 2 turns.",
            target=TargetKind.SELF,
            cost=8,
            cooldown=3,
            effects=(EffectSpec(EffectKind.EVADE, turns=2),),
        ),
    ),
)

CLERIC = ClassDef(
    key="cleric",
    name="Cleric",
    glyph="✚",
    role="Keeps the party up. Heals, shields, regen.",
    resource=Resource.MANA,
    stats=Stats(max_hp=120, max_mp=60, atk=10, mag=19, defense=18, speed=9, dodge=0.05, crit=0.05, mp_regen=4),
    abilities=(
        Ability(
            key="smite",
            name="Smite",
            blurb="1.1x MAG. Can't be dodged.",
            target=TargetKind.ENEMY,
            cost=4,
            power=1.1,
            scaling=Scaling.MAG,
            dodgeable=False,
        ),
        Ability(
            key="mend",
            name="Mend",
            blurb="Heal 1.3x MAG.",
            target=TargetKind.ALLY,
            cost=10,
            heal=1.3,
        ),
        Ability(
            key="renew",
            name="Renew",
            blurb="Cure poison and burn, then regen 0.4x MAG a turn for 3 turns.",
            target=TargetKind.ALLY,
            cost=8,
            cleanse=True,
            effects=(EffectSpec(EffectKind.REGEN, turns=3, power=0.4),),
        ),
        Ability(
            key="bulwark",
            name="Bulwark",
            blurb="Shield that absorbs 1.8x MAG for 3 turns.",
            target=TargetKind.ALLY,
            cost=12,
            cooldown=2,
            effects=(EffectSpec(EffectKind.SHIELD, turns=3, power=1.8),),
        ),
    ),
)

RANGER = ClassDef(
    key="ranger",
    name="Ranger",
    glyph="➶",
    role="Steady damage. Marks a target, never misses.",
    resource=Resource.MANA,
    stats=Stats(max_hp=126, max_mp=45, atk=19, mag=6, defense=21, speed=14, dodge=0.12, crit=0.10, mp_regen=4),
    abilities=(
        Ability(
            key="mark",
            name="Hunter's Mark",
            blurb="Mark for 3 turns: +25% damage taken, heals cut, can't dodge.",
            target=TargetKind.ENEMY,
            cost=5,
            dodgeable=False,
            effects=(EffectSpec(EffectKind.MARK, turns=3),),
        ),
        Ability(
            key="aimed",
            name="Aimed Shot",
            blurb="1.5x ATK. Never misses.",
            target=TargetKind.ENEMY,
            cost=8,
            power=1.5,
            sure_hit=True,
        ),
        Ability(
            key="volley",
            name="Volley",
            blurb="0.7x ATK to every enemy.",
            target=TargetKind.ALL_ENEMIES,
            cost=12,
            cooldown=2,
            power=0.7,
        ),
    ),
)

CLASSES: MappingProxyType[str, ClassDef] = MappingProxyType({c.key: c for c in (WARRIOR, MAGE, ROGUE, CLERIC, RANGER)})

ITEMS: MappingProxyType[ItemKind, ItemDef] = MappingProxyType(
    {
        ItemKind.POTION: ItemDef(ItemKind.POTION, "Potion", "Heal an ally for 45 HP.", TargetKind.ALLY, 45),
        ItemKind.ETHER: ItemDef(ItemKind.ETHER, "Ether", "Restore 25 MP to an ally.", TargetKind.ALLY, 25),
        ItemKind.BOMB: ItemDef(
            ItemKind.BOMB, "Bomb", "30 damage to every enemy. Can't miss.", TargetKind.ALL_ENEMIES, 30
        ),
        ItemKind.ANTIDOTE: ItemDef(
            ItemKind.ANTIDOTE, "Antidote", "Cure poison and burn, heal 10.", TargetKind.ALLY, 10
        ),
    }
)

STARTING_ITEMS: MappingProxyType[ItemKind, int] = MappingProxyType(
    {ItemKind.POTION: 2, ItemKind.ETHER: 1, ItemKind.BOMB: 1, ItemKind.ANTIDOTE: 1}
)
