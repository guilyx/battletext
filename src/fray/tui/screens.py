"""Screens: title → setup → class pick → battle → summary."""

from __future__ import annotations

import random
from collections import Counter
from typing import TYPE_CHECKING

from rich.text import Text
from textual import on
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Footer, Header, OptionList, RichLog, Static
from textual.widgets.option_list import Option

from ..describe import cost_text, needs_target
from ..engine import (
    CLASSES,
    ITEMS,
    Action,
    ActionKind,
    Battle,
    Combatant,
    Difficulty,
    EventKind,
    ItemKind,
    choose,
)
from . import theme
from .widgets import ClassCard, UnitCard, event_text, strip_text

if TYPE_CHECKING:
    from .app import FrayApp

LOGO = """\
███████ ██████   █████  ██    ██
██      ██   ██ ██   ██  ██  ██
█████   ██████  ███████   ████
██      ██   ██ ██   ██    ██
██      ██   ██ ██   ██    ██"""

MARK = """\
   ●
  ╱
 ●───●"""

DIGITS = [str(n) for n in range(1, 10)]


def logo_text() -> Text:
    """The block letters as coloured cells: crisp in every terminal and in SVG screenshots."""
    text = Text()
    for ch in LOGO:
        if ch == "█":
            text.append(" ", style=f"on {theme.HEADING}")
        else:
            text.append(ch)
    return text


class TitleScreen(Screen[None]):
    BINDINGS = [Binding("enter", "start", "Start"), Binding("q", "app.quit", "Quit")]

    def compose(self) -> ComposeResult:
        with Vertical(id="title-box"):
            yield Static(Text(MARK, style=theme.ACCENT), id="mark")
            yield Static(logo_text(), id="logo")
            yield Static(Text("Turn-based tactics in your terminal.", style=theme.BODY), id="tagline")
            yield Static(
                Text.assemble(("Enter", f"bold {theme.ACCENT}"), " start    ", ("Q", f"bold {theme.ACCENT}"), " quit"),
                id="press",
            )
        yield Footer()

    def action_start(self) -> None:
        self.app.push_screen(SetupScreen())


class SetupScreen(Screen[None]):
    BINDINGS = [Binding("escape", "app.pop_screen", "Back")]

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal(id="setup"):
            with Vertical(classes="setup-col"):
                yield Static("Mode", classes="setup-label")
                yield OptionList(
                    Option("Duel        1 v 1", id="duel"),
                    Option("Skirmish    2 v 2", id="skirmish"),
                    id="mode",
                )
            with Vertical(classes="setup-col"):
                yield Static("Difficulty", classes="setup-label")
                yield OptionList(
                    Option("Easy      random moves", id="easy"),
                    Option("Normal    greedy, reads the board", id="normal"),
                    Option("Hard      looks one turn ahead", id="hard"),
                    id="difficulty",
                )
        yield Static("↑↓ choose · Enter confirm · Esc back", id="hint")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#difficulty", OptionList).highlighted = 1
        self.query_one("#mode", OptionList).focus()

    @on(OptionList.OptionSelected, "#mode")
    def _mode(self, event: OptionList.OptionSelected) -> None:
        self.app_.mode_size = 2 if event.option.id == "skirmish" else 1
        self.query_one("#difficulty", OptionList).focus()

    @on(OptionList.OptionSelected, "#difficulty")
    def _difficulty(self, event: OptionList.OptionSelected) -> None:
        self.app_.difficulty = Difficulty(event.option.id or "normal")
        self.app.push_screen(ClassScreen())

    @property
    def app_(self) -> FrayApp:
        return self.app  # type: ignore[return-value]


class ClassScreen(Screen[None]):
    BINDINGS = [
        Binding("left", "move(-1)", "Prev", show=False),
        Binding("right", "move(1)", "Next", show=False),
        Binding("enter", "pick", "Pick"),
        Binding("escape", "app.pop_screen", "Back"),
        *[Binding(str(n), f"jump({n})", show=False) for n in range(1, 6)],
    ]

    def __init__(self) -> None:
        super().__init__()
        self.keys = list(CLASSES)
        self.index = 0
        self.picked: list[str] = []

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static(id="pick-title")
        with Horizontal(id="cards"):
            for n, key in enumerate(self.keys, 1):
                yield ClassCard(key, n)
        yield Static("←→ or 1-5 choose · Enter pick · Esc back · click works too", id="hint")
        yield Footer()

    def on_mount(self) -> None:
        self._sync()

    @property
    def app_(self) -> FrayApp:
        return self.app  # type: ignore[return-value]

    def _sync(self) -> None:
        size = self.app_.mode_size
        what = "your fighter" if size == 1 else f"fighter {len(self.picked) + 1} of {size}"
        chosen = "  ·  picked: " + ", ".join(CLASSES[k].name for k in self.picked) if self.picked else ""
        self.query_one("#pick-title", Static).update(
            Text.assemble(("Choose ", theme.BODY), (what, f"bold {theme.ACCENT}"), (chosen, theme.MUTED))
        )
        for i, card in enumerate(self.query(ClassCard)):
            card.set_class(i == self.index, "selected")

    def action_move(self, step: int) -> None:
        self.index = (self.index + step) % len(self.keys)
        self._sync()

    def action_jump(self, n: int) -> None:
        self.index = n - 1
        self._sync()

    def on_click(self, event: object) -> None:
        widget = getattr(event, "widget", None)
        while widget is not None and not isinstance(widget, ClassCard):
            widget = widget.parent
        if isinstance(widget, ClassCard):
            self.index = self.keys.index(widget.key)
            self.action_pick()

    def action_pick(self) -> None:
        self.picked.append(self.keys[self.index])
        if len(self.picked) < self.app_.mode_size:
            self._sync()
            return
        self.app_.start_battle(list(self.picked))


class BattleScreen(Screen[None]):
    BINDINGS = [
        Binding("escape", "back", "Back"),
        Binding("q", "app.quit", "Quit"),
        *[Binding(d, f"number({d})", show=False) for d in DIGITS],
    ]

    def __init__(self, battle: Battle, difficulty: Difficulty, delay: float) -> None:
        super().__init__()
        self.battle = battle
        self.difficulty = difficulty
        self.delay = delay
        self.brain = random.Random(battle.seed + 1)
        self.shown = 0
        self.mode = "wait"  # "action", "target" or "wait"
        self.pending: list[Action] = []
        self.team_of = {u.index: u.team for u in battle.units}

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static(id="strip")
        with Horizontal(id="arena"):
            with Vertical(id="party"):
                for u in self.battle.team(0):
                    yield UnitCard(u, foe=False)
            yield RichLog(id="log", wrap=True, min_width=20)
            with Vertical(id="foes"):
                for u in self.battle.team(1):
                    yield UnitCard(u, foe=True)
        with Horizontal(id="command"):
            yield OptionList(id="menu")
            yield Static(id="info")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#log", RichLog).border_title = "Battle log"
        self.query_one("#menu", OptionList).border_title = "Actions"
        self.query_one("#info", Static).border_title = "Details"
        self.refresh_view()
        self.next_turn()

    # ------------------------------------------------------------ drawing

    def refresh_view(self) -> None:
        b = self.battle
        current = None if b.outcome is not None else b.current
        for card in self.query(UnitCard):
            unit = b.units[card.unit.index]
            card.sync(unit, current=unit is current)
            card.remove_class("targeted")
        self.query_one("#strip", Static).update(strip_text(b.round, b.upcoming()))
        log = self.query_one("#log", RichLog)
        for event in b.log[self.shown :]:
            log.write(event_text(event, self.team_of))
        self.shown = len(b.log)

    def next_turn(self) -> None:
        b = self.battle
        menu = self.query_one("#menu", OptionList)
        if b.outcome is not None:
            self.mode = "wait"
            menu.clear_options()
            self.set_timer(max(self.delay, 0.01) * 1.5, self.show_summary)
            return
        actor = b.current
        if actor.team == 1:
            self.mode = "wait"
            menu.clear_options()
            menu.border_title = f"{actor.name} is thinking…"
            self.query_one("#info", Static).update(Text(f"{actor.cls.role}", style=theme.MUTED))
            self.set_timer(max(self.delay, 0.01), self.enemy_move)
            return
        self.show_actions(actor)

    def show_actions(self, actor: Combatant) -> None:
        self.mode = "action"
        menu = self.query_one("#menu", OptionList)
        menu.border_title = f"{actor.cls.glyph} {actor.name}: your move"
        legal = self.battle.legal_actions()
        options: list[Option] = []
        n = 1
        for ability in actor.abilities:
            usable = any(a.kind is ActionKind.ABILITY and a.key == ability.key for a in legal)
            why = self.battle.why_unavailable(actor, ability)
            right = why or cost_text(actor, ability)
            prompt = Text.assemble((f"{n} ", theme.FAINT), (f"{ability.name:<15}", "bold"), (right, theme.MUTED))
            options.append(Option(prompt, id=f"ability:{ability.key}", disabled=not usable))
            n += 1
        counts = self.battle.inventories[actor.team]
        for kind, item in ITEMS.items():
            if counts.get(kind, 0) <= 0:
                continue
            usable = any(a.kind is ActionKind.ITEM and a.key == kind.value for a in legal)
            right = f"x{counts[kind]}" if usable else f"x{counts[kind]} no use now"
            prompt = Text.assemble((f"{n} ", theme.FAINT), (f"{item.name:<15}", theme.HP_MID), (right, theme.MUTED))
            options.append(Option(prompt, id=f"item:{kind.value}", disabled=not usable))
            n += 1
        menu.set_options(options)
        first = next((i for i, o in enumerate(options) if not o.disabled), 0)
        menu.highlighted = first
        menu.focus()
        self._describe(options[first].id if options else None)

    def _describe(self, option_id: str | None) -> None:
        info = self.query_one("#info", Static)
        if self.mode == "target" or option_id is None:
            return
        actor = self.battle.current
        kind, key = option_id.split(":", 1)
        if kind == "ability":
            ability = actor.ability(key)
            body = Text.assemble(
                (ability.name, f"bold {theme.HEADING}"),
                (f"  {cost_text(actor, ability)}", theme.MUTED),
                (f"  cooldown {ability.cooldown}" if ability.cooldown else "", theme.MUTED),
                "\n",
                (ability.blurb, theme.BODY),
            )
            if ability.deals_damage:
                foes = self.battle.living(1 - actor.team)
                guesses = ", ".join(f"{f.name} ~{round(self.battle.expected_hit(actor, f, ability))}" for f in foes)
                body.append(f"\nExpected: {guesses}", style=theme.ACCENT)
        else:
            item = ITEMS[ItemKind(key)]
            body = Text.assemble((item.name, f"bold {theme.HP_MID}"), "\n", (item.blurb, theme.BODY))
        info.update(body)

    # ------------------------------------------------------------- input

    @on(OptionList.OptionHighlighted, "#menu")
    def _highlight(self, event: OptionList.OptionHighlighted) -> None:
        if self.mode == "action":
            self._describe(event.option.id)
        elif self.mode == "target" and event.option.id is not None:
            idx = int(event.option.id.split(":")[1])
            for card in self.query(UnitCard):
                card.set_class(card.unit.index == idx, "targeted")

    @on(OptionList.OptionSelected, "#menu")
    def _select(self, event: OptionList.OptionSelected) -> None:
        oid = event.option.id or ""
        if self.mode == "action":
            kind, key = oid.split(":", 1)
            akind = ActionKind.ABILITY if kind == "ability" else ActionKind.ITEM
            matches = [a for a in self.battle.legal_actions() if a.kind is akind and a.key == key]
            if not matches:
                return
            actor = self.battle.current
            target_kind = actor.ability(key).target if akind is ActionKind.ABILITY else ITEMS[ItemKind(key)].target
            if len(matches) == 1 or not needs_target(target_kind):
                self.perform(matches[0])
            else:
                self.pick_target(matches)
        elif self.mode == "target":
            idx = int(oid.split(":")[1])
            action = next(a for a in self.pending if a.target == idx)
            self.perform(action)

    def pick_target(self, actions: list[Action]) -> None:
        self.mode = "target"
        self.pending = actions
        menu = self.query_one("#menu", OptionList)
        menu.border_title = "Pick a target (Esc: back)"
        options = []
        for n, action in enumerate(actions, 1):
            assert action.target is not None
            unit = self.battle.units[action.target]
            colour = theme.ACCENT if unit.team == 0 else theme.FOE
            prompt = Text.assemble(
                (f"{n} ", theme.FAINT),
                (f"{unit.cls.glyph} {unit.name:<12}", f"bold {colour}"),
                (f"{unit.hp}/{unit.max_hp} HP", theme.MUTED),
            )
            options.append(Option(prompt, id=f"target:{action.target}"))
        menu.set_options(options)
        menu.highlighted = 0
        self.query_one("#info", Static).update(Text("↑↓ or number to aim · Enter confirm", style=theme.MUTED))
        assert actions[0].target is not None
        first = actions[0].target
        for card in self.query(UnitCard):
            card.set_class(card.unit.index == first, "targeted")

    def action_number(self, digit: str) -> None:
        if self.mode not in ("action", "target"):
            return
        menu = self.query_one("#menu", OptionList)
        index = int(digit) - 1
        if index >= menu.option_count or menu.get_option_at_index(index).disabled:
            return
        menu.highlighted = index
        menu.action_select()

    def action_back(self) -> None:
        if self.mode == "target":
            self.show_actions(self.battle.current)
            self.refresh_view()

    def perform(self, action: Action) -> None:
        self.mode = "wait"
        self.battle.act(action)
        self.refresh_view()
        self.next_turn()

    def enemy_move(self) -> None:
        if self.battle.outcome is not None or self.battle.current.team != 1:
            return
        self.battle.act(choose(self.battle, self.difficulty, self.brain))
        self.refresh_view()
        self.next_turn()

    def show_summary(self) -> None:
        self.app.push_screen(SummaryScreen(self.battle))


class SummaryScreen(Screen[None]):
    BINDINGS = [Binding("enter", "again", "Play again"), Binding("q", "app.quit", "Quit")]

    def __init__(self, battle: Battle) -> None:
        super().__init__()
        self.battle = battle

    def compose(self) -> ComposeResult:
        b = self.battle
        assert b.outcome is not None
        winner = b.outcome.winner
        headline, colour = (
            ("VICTORY", theme.ACCENT)
            if winner == 0
            else ("DEFEAT", theme.FOE)
            if winner == 1
            else ("DRAW", theme.HP_MID)
        )
        dealt: Counter[int] = Counter()
        healed: Counter[int] = Counter()
        crits: Counter[int] = Counter()
        dodges: Counter[int] = Counter()
        for e in b.log:
            if e.kind is EventKind.DAMAGE and e.actor is not None:
                dealt[e.actor] += e.amount
                crits[e.actor] += int(e.crit)
            elif e.kind is EventKind.HEAL and e.actor is not None:
                healed[e.actor] += e.amount
            elif e.kind is EventKind.MISS and e.target is not None:
                dodges[e.target] += 1
        table = Text()
        table.append(f"{'':<16}{'damage':>8}{'healing':>9}{'crits':>7}{'dodges':>8}   HP left\n", style=theme.MUTED)
        for u in b.units:
            colour_u = theme.ACCENT if u.team == 0 else theme.FOE
            table.append(f"{u.cls.glyph} {u.name:<14}", style=f"bold {colour_u}")
            table.append(f"{dealt[u.index]:>8}{healed[u.index]:>9}{crits[u.index]:>7}{dodges[u.index]:>8}")
            table.append(f"   {u.hp}/{u.max_hp}\n", style=theme.BODY)
        mvp = max(b.units, key=lambda u: dealt[u.index] + healed[u.index])
        yield Header()
        with Vertical(id="summary-box"):
            yield Static(Text(headline, style=f"bold {colour}"), id="headline")
            yield Static(
                Text(f"{b.outcome.rounds} rounds · seed {b.seed} · MVP {mvp.name}", style=theme.BODY), id="sub"
            )
            yield Static(table, id="table")
            yield Static(
                Text.assemble(
                    ("Enter", f"bold {theme.ACCENT}"), " play again    ", ("Q", f"bold {theme.ACCENT}"), " quit"
                ),
                id="press",
            )
        yield Footer()

    def action_again(self) -> None:
        self.app_.restart()

    @property
    def app_(self) -> FrayApp:
        return self.app  # type: ignore[return-value]
