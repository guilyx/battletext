"""Small widgets: unit cards, the turn-order strip, class cards, and how log events are coloured."""

from __future__ import annotations

from rich.text import Text
from textual.widgets import Static

from ..engine import CLASSES, ClassDef, Combatant, Event, EventKind, Resource
from ..engine.effects import HARMFUL, ICONS
from . import theme

BAR = 18


def bar(value: int, maximum: int, colour: str, width: int = BAR) -> Text:
    filled = 0 if maximum <= 0 else round(width * value / maximum)
    if value > 0:
        filled = max(1, filled)  # 1 HP left still shows a sliver
    # Coloured spaces rather than █: every terminal and the SVG export draw them as solid cells.
    return Text.assemble((" " * filled, f"on {colour}"), (" " * (width - filled), f"on {theme.LINE}"))


def hp_colour(unit: Combatant) -> str:
    frac = unit.hp / unit.max_hp
    return theme.HP_HIGH if frac > 0.5 else theme.HP_MID if frac > 0.25 else theme.HP_LOW


def unit_text(unit: Combatant) -> Text:
    if not unit.alive:
        return Text.assemble(("\n  down\n", f"italic {theme.FAINT}"))
    res_colour = theme.RAGE if unit.cls.resource is Resource.RAGE else theme.ACCENT
    res_label = "RG" if unit.cls.resource is Resource.RAGE else "MP"
    text = Text.assemble(
        ("HP ", theme.MUTED),
        bar(unit.hp, unit.max_hp, hp_colour(unit)),
        (f" {unit.hp:>3}/{unit.max_hp}", "bold"),
        "\n",
        (f"{res_label} ", theme.MUTED),
        bar(unit.mp, unit.max_mp, res_colour),
        (f" {unit.mp:>3}/{unit.max_mp}", theme.BODY),
        "\n",
    )
    if unit.effects:
        for e in unit.effects:
            colour = theme.HP_LOW if e.kind in HARMFUL else theme.HP_HIGH
            stacks = f" x{e.stacks}" if e.stacks > 1 else ""
            text.append(f"{ICONS[e.kind]} {e.kind.value}{stacks} {e.turns}t  ", style=colour)
    else:
        text.append("no effects", style=theme.FAINT)
    return text


class UnitCard(Static):
    """One fighter: HP and MP/rage bars, status effects. Border title is the name."""

    def __init__(self, unit: Combatant, *, foe: bool) -> None:
        super().__init__(id=f"unit-{unit.index}", classes="unit foe" if foe else "unit ally")
        self.unit = unit

    def sync(self, unit: Combatant, *, current: bool) -> None:
        self.unit = unit
        self.border_title = f"{unit.cls.glyph} {unit.name}"
        self.border_subtitle = unit.cls.name if unit.name != unit.cls.name else ""
        self.set_class(current, "current")
        self.set_class(not unit.alive, "down")
        self.update(unit_text(unit))


def strip_text(round_no: int, upcoming: list[Combatant], player_team: int = 0) -> Text:
    text = Text.assemble((f" Round {round_no} ", f"bold {theme.BG} on {theme.ACCENT}"), "  ")
    for i, unit in enumerate(upcoming):
        colour = theme.ACCENT if unit.team == player_team else theme.FOE
        style = f"bold reverse {colour}" if i == 0 else colour
        text.append(f" {unit.cls.glyph} {unit.name} ", style=style)
        if i < len(upcoming) - 1:
            text.append(" › ", style=theme.FAINT)
    if not upcoming:
        text.append("—", style=theme.FAINT)
    return text


def event_text(event: Event, names_team: dict[int, int]) -> Text:
    """Colour one log line by what happened."""
    k = event.kind
    if k is EventKind.ROUND:
        return Text(f"── {event.text.split(':')[0]} ──", style=f"bold {theme.ACCENT}")
    if k is EventKind.ACTION:
        team = names_team.get(event.actor if event.actor is not None else -1, 0)
        return Text("› " + event.text, style=f"bold {theme.ACCENT if team == 0 else theme.FOE}")
    if k is EventKind.DAMAGE:
        if event.crit:
            return Text("  ✷ " + event.text, style=f"bold {theme.HP_MID}")
        return Text("  " + event.text, style=theme.HP_LOW)
    if k is EventKind.HEAL:
        return Text("  " + event.text, style=theme.HP_HIGH)
    if k is EventKind.MISS:
        return Text("  " + event.text, style=f"italic {theme.MUTED}")
    if k is EventKind.EFFECT_ON:
        return Text("  " + event.text, style=theme.HP_MID)
    if k is EventKind.DEFEAT:
        return Text("  ✖ " + event.text, style=f"bold {theme.HP_LOW}")
    if k is EventKind.OUTCOME:
        return Text("★ " + event.text, style=f"bold {theme.ACCENT}")
    if k is EventKind.SKIP:
        return Text("  " + event.text, style=theme.HP_MID)
    return Text("  " + event.text, style=theme.MUTED)


def class_card_text(cls: ClassDef, number: int) -> Text:
    s = cls.stats
    res = "Rage" if cls.resource is Resource.RAGE else "MP"
    text = Text.assemble(
        (f"{cls.role}\n\n", f"italic {theme.BODY}"),
        ("HP   ", theme.MUTED),
        bar(s.max_hp, 170, theme.HP_HIGH, 8),
        f" {s.max_hp}\n",
        (f"{res:<5}", theme.MUTED),
        bar(s.max_mp, 100, theme.RAGE if cls.resource is Resource.RAGE else theme.ACCENT, 8),
        f" {s.max_mp}\n",
        ("ATK  ", theme.MUTED),
        bar(s.atk, 24, theme.BODY, 8),
        f" {s.atk}\n",
        ("MAG  ", theme.MUTED),
        bar(s.mag, 24, theme.BODY, 8),
        f" {s.mag}\n",
        ("DEF  ", theme.MUTED),
        bar(s.defense, 32, theme.BODY, 8),
        f" {s.defense}\n",
        ("SPD  ", theme.MUTED),
        f"{s.speed:<4}",
        ("DGE ", theme.MUTED),
        f"{s.dodge:.0%}\n",
        ("CRIT ", theme.MUTED),
        f"{s.crit:.0%}\n\n",
    )
    for ability in cls.abilities:
        cost = f"{ability.cost} {res}" if ability.cost else ""
        text.append(f"{ability.name}", style=f"bold {theme.HEADING}")
        text.append(f"  {cost}\n", style=theme.MUTED)
        text.append(f"{ability.blurb}\n", style=theme.BODY)
    return text


class ClassCard(Static):
    def __init__(self, key: str, number: int) -> None:
        super().__init__(classes="classcard", id=f"class-{key}")
        self.key = key
        cls = CLASSES[key]
        self.border_title = f"{number} {cls.glyph} {cls.name}"
        self.update(class_card_text(cls, number))
