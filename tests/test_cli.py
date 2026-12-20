from __future__ import annotations

import pytest

from fray.cli import Setup, build_parser, main, parse_team, play_plain
from fray.engine import Difficulty


def test_scripted_plain_game_finishes() -> None:
    setup = Setup(["ranger"], ["mage"], Difficulty.EASY, seed=11)
    lines: list[str] = []
    code = play_plain(setup, ask=lambda _: "1", say=lines.append)  # always "Attack"
    assert code in (0, 1, 2)
    assert lines[0].startswith("Fray · seed 11")
    assert any("Round 1" in line for line in lines)


def test_eof_exits_cleanly() -> None:
    def no_input(_: str) -> str:
        raise EOFError

    setup = Setup(["ranger"], ["mage"], Difficulty.EASY, seed=11)
    with pytest.raises(SystemExit, match="No more input"):
        play_plain(setup, ask=no_input, say=lambda _: None)


def test_main_auto_runs(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["--no-tui", "--auto", "--seed", "1", "--mode", "skirmish", "--difficulty", "hard"])
    assert code == 0  # even when the AI's side loses
    assert "seed 3" in capsys.readouterr().out


def test_bad_class_names_are_rejected() -> None:
    import random

    with pytest.raises(SystemExit, match="unknown class"):
        parse_team("wizard", 1, random.Random(0))
    with pytest.raises(SystemExit, match="needs 2"):
        parse_team("mage", 2, random.Random(0))


def test_parser_defaults() -> None:
    args = build_parser().parse_args([])
    assert (args.mode, args.difficulty, args.no_tui) == ("duel", "normal", False)
