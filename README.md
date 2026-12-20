# Fray

A turn-based battle game for your terminal. Five classes, status effects, duels and 2v2 skirmishes, and an enemy that can think a turn ahead.

[![CI](https://github.com/guilyx/battletext/actions/workflows/ci.yml/badge.svg)](https://github.com/guilyx/battletext/actions/workflows/ci.yml)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-8b95f0?style=flat)](pyproject.toml)
[![Textual](https://img.shields.io/badge/TUI-Textual-8b95f0?style=flat)](https://textual.textualize.io/)
[![License: BSD-3](https://img.shields.io/badge/license-BSD--3-8b95f0?style=flat)](LICENSE)

![Fray: picking a Rogue, then a duel with poison, crits and dodges, to victory](docs/fray-demo.gif)

It started in 2019 as `battletext`, a one-file Python duel with a placeholder name. This is the rebuild: same idea, taken seriously. The repo keeps its old name.

## Learn from this project

How to build a small game properly: a pure engine, seeded dice, status-effect stacking, AI as search, a Textual UI and balance by simulation. Plus the five real bugs from the 2019 version. Flashcards in [docs/LEARNING.md](docs/LEARNING.md).

## Play

You need [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/guilyx/battletext.git && cd battletext
uv run fray                 # the TUI
uv run fray --seed 42       # same seed, same dice: replay a fight
```

Plain text, for scripts and pipes:

```bash
uv run fray --no-tui --party rogue --enemies cleric --difficulty hard
uv run fray --no-tui --auto --mode skirmish --seed 7     # AI plays both sides
```

## How a fight works

- **Turn order** follows speed. The strip at the top shows who's next.
- **Damage** is cut by defense (`100 / (100 + DEF)`); spells count half of it. Physical hits can be **dodged**; **crits** do 1.5x.
- **Status effects** last a number of the target's turns: poison (stacks to 3), burn, stun, shield, mark, regen, guard, evade. Poison and marks also cut healing.
- **Items** are shared by the team: 2 potions, 1 ether, 1 bomb, 1 antidote.
- **Guard** halves damage until your next turn and gives back 8 MP or rage.
- After round 15, **fatigue** hurts everyone a little more each round. Round 40 is a draw.

## Classes

| Class | Plays like | Abilities |
| :--- | :--- | :--- |
| ⚔ **Warrior** | Tank. No mana: builds rage when hit and when attacking. | Cleave (all enemies), Shield Bash (stun, can't miss), Second Wind (heal + guard) |
| ✦ **Mage** | Glass cannon. Spells can't be dodged. | Arcane Bolt, Fireball (burn), Meteor (all enemies + burn) |
| ◆ **Rogue** | Fast, 20% dodge, 15% crit. | Envenom (stacking poison), Backstab (+35% crit), Smoke Bomb (+30% dodge) |
| ✚ **Cleric** | Keeps the party alive. | Smite, Mend (heal), Renew (cleanse + regen), Bulwark (shield) |
| ➶ **Ranger** | Steady damage, sets up kills. | Hunter's Mark (+25% damage taken, no dodge), Aimed Shot (never misses), Volley |

Everyone also has **Attack** and **Guard**. Full numbers are on the class-select screen.

![Class select](docs/fray-classes.png)

## Keys

| Key | Does |
| :--- | :--- |
| `↑` `↓` / `←` `→` | move |
| `Enter` | confirm |
| `1`–`9` | pick an action or target directly |
| `Esc` | back (out of the target list) |
| `Q` | quit |

The mouse works too.

## Enemy AI

| Difficulty | How it picks |
| :--- | :--- |
| Easy | a random legal move |
| Normal | greedy: scores every move (damage, kills, heals, effects, cost) in "percent of a health bar" and takes the best |
| Hard | one-ply expectimax: tries every move on 4 copies of the fight with different dice, lets everyone else answer greedily, and averages the result |

![A 2v2 skirmish in progress](docs/fray-skirmish.png)

## Balance

Win rate of the row class against the column class, normal AI on both sides, 400 duels per pairing (half with each side going first). Reproduce with `uv run python -m fray.balance --games 400`.

<!-- balance:start -->
| row beats column | Warrior | Mage | Rogue | Cleric | Ranger |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **Warrior** | — | 58% | 43% | 46% | 59% |
| **Mage** | 42% | — | 40% | 58% | 50% |
| **Rogue** | 57% | 60% | — | 63% | 48% |
| **Cleric** | 54% | 42% | 37% | — | 50% |
| **Ranger** | 41% | 50% | 52% | 50% | — |

Closest to lopsided: Cleric vs Rogue at 37%. Target was nothing worse than 35/65.
<!-- balance:end -->

## Develop

```bash
uv sync
uv run pytest               # engine, regressions, hypothesis invariants, AI, headless TUI games
uv run mypy                 # --strict
uv run ruff check . && uv run ruff format --check .
```

```
src/fray/engine/   rules and data, no I/O: model, content, effects, battle, ai, events
src/fray/tui/      Textual app: screens, widgets, Ink & Iris theme
src/fray/cli.py    `fray` entry point and --no-tui mode
src/fray/balance.py  win-rate matrix
scripts/           demo recorder
tests/
```

## License

[BSD 3-Clause](LICENSE)
