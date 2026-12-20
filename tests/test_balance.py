from __future__ import annotations

from fray.balance import main, matrix, render, worst
from fray.engine import Difficulty


def test_matrix_is_complementary() -> None:
    rates = matrix(6, Difficulty.EASY, ["mage", "rogue", "cleric"])
    for (a, b), r in rates.items():
        assert r + rates[(b, a)] == 1
    table = render(rates, ["mage", "rogue", "cleric"])
    assert table.count("\n") == 4
    (a, b), rate = worst(rates)
    assert rate <= 0.5


def test_no_pairing_is_hopeless() -> None:
    """A loose guard: the README's matrix uses 400 games; this catches a big regression in seconds."""
    rates = matrix(40, Difficulty.NORMAL)
    assert min(rates.values()) >= 0.2


def test_main_prints_a_table(capsys) -> None:  # type: ignore[no-untyped-def]
    main(["--games", "2", "--difficulty", "easy"])
    assert "Worst pairing" in capsys.readouterr().out
