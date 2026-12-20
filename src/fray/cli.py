"""Command line: `fray` opens the TUI, `fray --no-tui` plays in plain text (scriptable)."""

from __future__ import annotations

import argparse
import random
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from .describe import action_name, unit_line
from .engine import CLASSES, Battle, Difficulty, choose

Ask = Callable[[str], str]
Say = Callable[[str], None]

MODES = {"duel": 1, "skirmish": 2}


@dataclass(frozen=True, slots=True)
class Setup:
    party: list[str]
    enemies: list[str]
    difficulty: Difficulty
    seed: int


def pick_enemies(size: int, rng: random.Random) -> list[str]:
    return rng.sample(list(CLASSES), size)


def parse_team(text: str | None, size: int, rng: random.Random) -> list[str]:
    if not text:
        return pick_enemies(size, rng)
    keys = [k.strip().lower() for k in text.split(",") if k.strip()]
    unknown = [k for k in keys if k not in CLASSES]
    if unknown:
        raise SystemExit(f"unknown class: {', '.join(unknown)} (pick from {', '.join(CLASSES)})")
    if len(keys) != size:
        raise SystemExit(f"this mode needs {size} class(es), got {len(keys)}")
    return keys


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="fray", description="Fray: a turn-based terminal battle game.")
    parser.add_argument("--no-tui", action="store_true", help="plain text mode, reads moves from stdin")
    parser.add_argument("--mode", choices=list(MODES), default="duel", help="duel (1v1) or skirmish (2v2)")
    parser.add_argument("--difficulty", choices=[d.value for d in Difficulty], default="normal")
    parser.add_argument("--party", help=f"your class(es), comma separated: {', '.join(CLASSES)}")
    parser.add_argument("--enemies", help="enemy class(es); random if left out")
    parser.add_argument("--seed", type=int, help="dice seed: the same seed and moves replay the same fight")
    parser.add_argument("--auto", action="store_true", help="--no-tui only: the AI plays your side too")
    return parser


def play_plain(setup: Setup, *, auto: bool = False, ask: Ask = input, say: Say = print) -> int:
    """Run one battle in plain text. Returns 0 on a win, 1 on a loss, 2 on a draw."""
    battle = Battle.create([setup.party, setup.enemies], seed=setup.seed)
    enemy_brain = random.Random(setup.seed + 1)
    auto_brain = random.Random(setup.seed + 2)
    say(f"Fray · seed {setup.seed} · {setup.difficulty.value}")
    shown = 0
    while battle.outcome is None:
        for event in battle.log[shown:]:
            say(f"  {event.text}")
        shown = len(battle.log)
        actor = battle.current
        if actor.team == 1 or auto:
            brain = enemy_brain if actor.team == 1 else auto_brain
            difficulty = setup.difficulty if actor.team == 1 else Difficulty.NORMAL
            battle.act(choose(battle, difficulty, brain))
            continue
        say("")
        for unit in battle.units:
            say(("> " if unit is actor else "  ") + unit_line(unit))
        actions = battle.legal_actions()
        for i, action in enumerate(actions, 1):
            say(f"  {i:>2}) {action_name(battle, action)}")
        battle.act(actions[read_choice(ask, say, f"{actor.name}, pick 1-{len(actions)}: ", len(actions))])
    for event in battle.log[shown:]:
        say(f"  {event.text}")
    winner = battle.outcome.winner
    say("Victory." if winner == 0 else "Defeat." if winner == 1 else "Draw.")
    return 0 if winner == 0 else 1 if winner == 1 else 2


def read_choice(ask: Ask, say: Say, prompt: str, count: int) -> int:
    """Ask until the answer is a number in 1..count. Returns a 0-based index. EOF quits cleanly."""
    while True:
        try:
            raw = ask(prompt)
        except EOFError:
            raise SystemExit("\nNo more input: bye.") from None
        try:
            n = int(raw.strip())
        except ValueError:
            say(f"  '{raw.strip()}' is not a number.")
            continue
        if 1 <= n <= count:
            return n - 1
        say(f"  Pick a number from 1 to {count}.")


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    seed = args.seed if args.seed is not None else random.SystemRandom().randrange(1_000_000)
    size = MODES[args.mode]
    picker = random.Random(seed)
    if args.no_tui:
        party = parse_team(args.party, size, picker) if (args.party or args.auto) else None
        if party is None:
            raise SystemExit("--no-tui needs --party (or --auto)")
        enemies = parse_team(args.enemies, size, picker)
        setup = Setup(party, enemies, Difficulty(args.difficulty), seed)
        play_plain(setup, auto=args.auto)
        return 0  # a finished game is a success, whoever won
    if not sys.stdout.isatty():
        raise SystemExit("The TUI needs a terminal. Use --no-tui for pipes and scripts.")
    from .tui.app import FrayApp  # imported late: plain mode never loads Textual

    FrayApp(seed=seed).run()
    return 0
