"""Record the README demo: drive the real app headless and save one SVG frame per step.

    uv run python scripts/record_demo.py out/            # frames + manifest.json
    node scripts/render_frames.mjs out/                  # SVG -> PNG (Playwright)
    then ffmpeg (see docs/LEARNING.md, "How the demo is made")

The player's moves are picked by the engine's greedy AI and typed in as keypresses, so the
recording is a real game: the same seed always records the same fight.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

from textual.pilot import Pilot
from textual.widgets import OptionList

from fray.engine import ActionKind, Battle, greedy
from fray.tui.app import FrayApp
from fray.tui.screens import BattleScreen, SummaryScreen

SIZE = (120, 36)


class Recorder:
    def __init__(self, app: FrayApp, out: Path, prefix: str) -> None:
        self.app = app
        self.out = out
        self.prefix = prefix
        self.frames: list[dict[str, object]] = []

    def snap(self, seconds: float, tag: str = "") -> None:
        name = f"{self.prefix}-{len(self.frames):03d}{'-' + tag if tag else ''}.svg"
        self.app.save_screenshot(name, str(self.out))
        self.frames.append({"file": name, "duration": seconds})


async def settle(pilot: Pilot[None], app: FrayApp) -> None:
    """Let enemy timers fire until it is the player's move or the battle is over."""
    for _ in range(200):
        await pilot.pause(0.02)
        screen = app.screen
        if isinstance(screen, SummaryScreen):
            return
        if isinstance(screen, BattleScreen) and screen.mode == "action":
            return


async def walk_to(pilot: Pilot[None], menu: OptionList, index: int) -> None:
    """Arrow down to `index` like a person would (the cursor skips greyed-out options)."""
    for _ in range(menu.option_count):
        if menu.highlighted == index:
            return
        await pilot.press("down" if (menu.highlighted or 0) < index else "up")
    raise RuntimeError(f"could not reach option {index}")


async def player_move(pilot: Pilot[None], app: FrayApp, rec: Recorder, brain_seed: int) -> None:
    import random

    screen = app.screen
    assert isinstance(screen, BattleScreen)
    battle: Battle = screen.battle
    action = greedy(battle, random.Random(brain_seed + battle.round))
    menu = screen.query_one("#menu", OptionList)
    prefix = "ability" if action.kind is ActionKind.ABILITY else "item"
    oid = f"{prefix}:{action.key}"
    index = next(i for i in range(menu.option_count) if menu.get_option_at_index(i).id == oid)
    await walk_to(pilot, menu, index)
    await pilot.pause()
    rec.snap(0.9, "pick")
    await pilot.press("enter")
    await pilot.pause()
    if screen.mode == "target":
        tid = f"target:{action.target}"
        t_index = next(i for i in range(menu.option_count) if menu.get_option_at_index(i).id == tid)
        await walk_to(pilot, menu, t_index)
        await pilot.pause()
        rec.snap(0.9, "target")
        await pilot.press("enter")
        await pilot.pause()


async def record_duel(out: Path, seed: int, class_index: int, rec_prefix: str) -> Recorder:
    app = FrayApp(seed=seed, delay=0.05)
    rec = Recorder(app, out, rec_prefix)
    async with app.run_test(size=SIZE) as pilot:
        await pilot.pause()
        rec.snap(2.0, "title")
        await pilot.press("enter")
        await pilot.pause()
        rec.snap(1.0, "setup")
        await pilot.press("enter")
        await pilot.pause()
        rec.snap(0.8, "setup")
        await pilot.press("enter")
        await pilot.pause()
        rec.snap(0.9, "class")
        for _ in range(class_index):
            await pilot.press("right")
            await pilot.pause()
            rec.snap(0.6, "class")
        await pilot.press("enter")
        await settle(pilot, app)
        rec.snap(1.2, "battle")
        while not isinstance(app.screen, SummaryScreen):
            await player_move(pilot, app, rec, seed)
            rec.snap(0.8, "hit")
            await settle(pilot, app)
            if isinstance(app.screen, BattleScreen):
                rec.snap(0.9, "turn")
        await pilot.pause()
        rec.snap(3.0, "summary")
    return rec


async def record_skirmish(out: Path, seed: int, turns: int) -> Recorder:
    """A few turns of 2v2 for the mid-battle still."""
    app = FrayApp(seed=seed, delay=0.05)
    rec = Recorder(app, out, "skirmish")
    async with app.run_test(size=SIZE) as pilot:
        await pilot.press("enter", "down", "enter", "enter")
        await pilot.press("4", "enter", "3", "enter")  # Cleric + Rogue
        await settle(pilot, app)
        for _ in range(turns):
            if isinstance(app.screen, SummaryScreen):
                break
            await player_move(pilot, app, rec, seed)
            await settle(pilot, app)
        rec.snap(1.0, "mid")
    return rec


def main(argv: list[str]) -> int:
    out = Path(argv[1] if len(argv) > 1 else "demo-frames")
    seed = int(argv[2]) if len(argv) > 2 else 46
    out.mkdir(parents=True, exist_ok=True)
    duel = asyncio.run(record_duel(out, seed, class_index=2, rec_prefix="duel"))  # Rogue
    skirmish = asyncio.run(record_skirmish(out, seed, turns=4))
    (out / "manifest.json").write_text(json.dumps({"duel": duel.frames, "skirmish": skirmish.frames}, indent=1))
    print(f"{len(duel.frames)} duel frames, {sum(float(str(f['duration'])) for f in duel.frames):.1f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
