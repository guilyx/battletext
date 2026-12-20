"""Balance check: N AI-vs-AI duels per class pairing, printed as a win-rate matrix.

    uv run python -m fray.balance --games 200

Each pairing plays half its games with each class listed first, so turn order ties and
team position cancel out. Draws count as half a win for each side.
"""

from __future__ import annotations

import argparse
import random
from collections.abc import Sequence

from .engine import CLASSES, Battle, Difficulty, choose


def duel(a: str, b: str, seed: int, difficulty: Difficulty) -> float:
    """Play one duel; return a's score (1 win, 0.5 draw, 0 loss)."""
    flip = seed % 2 == 1
    teams = [[b], [a]] if flip else [[a], [b]]
    battle = Battle.create(teams, seed=seed)
    brains = [random.Random(seed * 2 + 1), random.Random(seed * 2 + 2)]
    while battle.outcome is None:
        team = battle.current.team
        battle.act(choose(battle, difficulty, brains[team]))
    winner = battle.outcome.winner
    if winner is None:
        return 0.5
    a_team = 1 if flip else 0
    return 1.0 if winner == a_team else 0.0


def matrix(games: int, difficulty: Difficulty, keys: Sequence[str] | None = None) -> dict[tuple[str, str], float]:
    keys = list(keys or CLASSES)
    rates: dict[tuple[str, str], float] = {}
    for i, a in enumerate(keys):
        for b in keys[i + 1 :]:
            wins = sum(duel(a, b, seed, difficulty) for seed in range(games))
            rates[(a, b)] = wins / games
            rates[(b, a)] = 1 - wins / games
    return rates


def render(rates: dict[tuple[str, str], float], keys: Sequence[str] | None = None) -> str:
    """A Markdown table: row class's win rate against column class."""
    keys = list(keys or CLASSES)
    names = [CLASSES[k].name for k in keys]
    lines = ["| row beats column | " + " | ".join(names) + " |", "| :--- |" + " ---: |" * len(keys)]
    for a in keys:
        cells = ["—" if a == b else f"{rates[(a, b)]:.0%}" for b in keys]
        lines.append(f"| **{CLASSES[a].name}** | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def worst(rates: dict[tuple[str, str], float]) -> tuple[tuple[str, str], float]:
    pair = min(rates, key=lambda p: rates[p])
    return pair, rates[pair]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m fray.balance", description=__doc__.splitlines()[0])
    parser.add_argument("--games", type=int, default=200, help="duels per pairing (default 200)")
    parser.add_argument("--difficulty", choices=[d.value for d in Difficulty], default="normal")
    args = parser.parse_args(argv)
    rates = matrix(args.games, Difficulty(args.difficulty))
    print(render(rates))
    (a, b), rate = worst(rates)
    print(
        f"\nWorst pairing: {CLASSES[a].name} vs {CLASSES[b].name} at {rate:.0%} ({args.games} games, {args.difficulty})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
