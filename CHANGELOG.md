# Changelog

## 2.0.0: Fray (2026-12)

The 2019 battletext script, rebuilt as **Fray**.

- Five classes with their own resource and 3–4 abilities: Warrior, Mage, Rogue, Cleric, Ranger.
- Defense, dodge, crits, speed-based turn order, cooldowns.
- Status effects with durations: poison (stacks), burn, stun, shield, mark, regen, guard, evade.
- Shared team items: potion, ether, bomb, antidote.
- Duel (1v1) and skirmish (2v2) with target picking.
- Enemy AI at three difficulties: random, greedy, one-ply expectimax.
- Seeded dice (`--seed`): same seed and moves, same fight.
- Textual TUI, plus `--no-tui` plain mode for scripts.
- Balance simulator (`python -m fray.balance`) and a tuned win-rate matrix.
- Pure engine with tests: unit, one regression test per 2019 bug, hypothesis invariants, AI, and headless TUI runs.
- uv, ruff, mypy --strict, GitHub Actions on Python 3.12 and 3.13, Dependabot.

## 0.2.0 (2019)

Original single-file duel: attack, magic, items, ANSI health bars. Code is in the git history at
[`3eb2e89`](https://github.com/guilyx/battletext/tree/3eb2e89d35282f7f802b6cebef34d79b79eaee96/battle_game).
