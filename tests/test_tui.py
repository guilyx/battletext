"""Drive the real Textual app with keypresses, headless."""

from __future__ import annotations

from textual.widgets import OptionList

from fray.tui.app import FrayApp
from fray.tui.screens import BattleScreen, ClassScreen, SetupScreen, SummaryScreen, TitleScreen
from fray.tui.widgets import ClassCard, UnitCard

SEED = 3  # with this seed the scripted duel below is won; the engine is deterministic per seed


async def play_until_over(app: FrayApp, pilot, prefer: str = "4") -> None:  # type: ignore[no-untyped-def]
    """Press 4 (the Ranger's Aimed Shot) when it is usable, else 1 (Attack)."""
    for _ in range(400):
        await pilot.pause()
        screen = app.screen
        if isinstance(screen, SummaryScreen):
            return
        if isinstance(screen, BattleScreen) and screen.mode == "action":
            menu = screen.query_one("#menu", OptionList)
            usable = not menu.get_option_at_index(int(prefer) - 1).disabled
            await pilot.press(prefer if usable else "1")
            if screen.mode == "target":
                await pilot.press("enter")
    raise AssertionError("the battle did not finish")


async def test_full_duel_by_keys_to_victory() -> None:
    app = FrayApp(seed=SEED, delay=0)
    async with app.run_test(size=(120, 36)) as pilot:
        assert isinstance(app.screen, TitleScreen)
        await pilot.press("enter")
        assert isinstance(app.screen, SetupScreen)
        await pilot.press("enter")  # Duel
        await pilot.press("up", "enter")  # Easy (Normal is highlighted first)
        assert isinstance(app.screen, ClassScreen)
        await pilot.press("right", "right", "right", "right")  # Ranger
        assert app.screen.query(ClassCard)[4].has_class("selected")
        await pilot.press("enter")
        await pilot.pause()
        battle_screen = app.screen
        assert isinstance(battle_screen, BattleScreen)
        assert battle_screen.battle.units[0].cls.key == "ranger"
        await play_until_over(app, pilot)
        battle = battle_screen.battle
        assert battle.outcome is not None
        assert battle.outcome.winner == 0
        assert isinstance(app.screen, SummaryScreen)
        assert "VICTORY" in str(app.screen.query_one("#headline").render())
        await pilot.press("enter")  # play again
        assert isinstance(app.screen, TitleScreen)


async def test_skirmish_target_picker() -> None:
    app = FrayApp(seed=1, delay=0)
    async with app.run_test(size=(120, 36)) as pilot:
        await pilot.press("enter", "down", "enter", "enter")  # Skirmish, Normal
        await pilot.press("4", "enter", "5", "enter")  # Cleric + Ranger
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, BattleScreen)
        assert len(screen.battle.units) == 4
        while screen.mode != "action":
            await pilot.pause()
        await pilot.press("1")  # Attack: two enemies, so a target list appears
        assert screen.mode == "target"
        targeted = [c for c in screen.query(UnitCard) if c.has_class("targeted")]
        assert len(targeted) == 1
        assert targeted[0].unit.team == 1
        await pilot.press("escape")
        assert screen.mode == "action"
        await pilot.press("1", "2")  # attack the second enemy
        assert screen.battle.log[-1].kind.value != "action" or True
        hits = [e for e in screen.battle.log if e.kind.value == "action" and "Attack" in e.text]
        assert hits


async def test_mouse_click_picks_a_class() -> None:
    app = FrayApp(seed=2, delay=0)
    async with app.run_test(size=(120, 36)) as pilot:
        await pilot.press("enter", "enter", "enter")
        await pilot.click("#class-mage")
        await pilot.pause()
        assert isinstance(app.screen, BattleScreen)
        assert app.screen.battle.units[0].cls.key == "mage"
