"""The Textual app: holds the choices made on the setup screens and starts battles."""

from __future__ import annotations

import random
from pathlib import Path

from textual.app import App

from ..engine import CLASSES, Battle, Difficulty
from .screens import BattleScreen, TitleScreen
from .theme import INK_IRIS


class FrayApp(App[None]):
    CSS_PATH = Path(__file__).with_name("fray.tcss")
    TITLE = "Fray"

    def __init__(self, seed: int = 0, *, delay: float = 0.6) -> None:
        super().__init__()
        self.seed = seed
        self.delay = delay  # pause before each enemy move; tests use 0
        self.mode_size = 1
        self.difficulty = Difficulty.NORMAL
        self.games = 0

    def on_mount(self) -> None:
        self.register_theme(INK_IRIS)
        self.theme = "ink-iris"
        self.push_screen(TitleScreen())

    def start_battle(self, party: list[str]) -> None:
        seed = self.seed + self.games
        enemies = random.Random(seed).sample(list(CLASSES), self.mode_size)
        battle = Battle.create([party, enemies], seed=seed)
        mode = "Duel" if self.mode_size == 1 else "Skirmish"
        self.sub_title = f"{mode} · {self.difficulty.value.title()} · seed {seed}"
        self.push_screen(BattleScreen(battle, self.difficulty, self.delay))

    def restart(self) -> None:
        self.games += 1
        self.sub_title = ""
        while len(self.screen_stack) > 2:
            self.pop_screen()
