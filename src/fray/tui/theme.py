"""Ink & Iris (guilyx/branding) as a Textual theme, plus the few game colours the brand leaves open."""

from __future__ import annotations

from textual.theme import Theme

BG = "#12141b"
RAISED = "#1a1d26"
LINE = "#2c3040"
HEADING = "#e8eaf0"
BODY = "#aeb3c2"
MUTED = "#858b9c"
FAINT = "#616779"
ACCENT = "#8b95f0"

# Game colours. Muted so they sit next to the periwinkle without shouting.
HP_HIGH = "#7fcfa3"
HP_MID = "#e8c37a"
HP_LOW = "#f07c8c"
RAGE = "#e8a07a"
FOE = "#f0a3b0"

INK_IRIS = Theme(
    name="ink-iris",
    primary=ACCENT,
    secondary=BODY,
    accent=ACCENT,
    foreground=HEADING,
    background=BG,
    surface=RAISED,
    panel=LINE,
    warning=HP_MID,
    error=HP_LOW,
    success=HP_HIGH,
    dark=True,
    variables={
        "footer-key-foreground": ACCENT,
        "block-cursor-background": ACCENT,
        "block-cursor-foreground": BG,
    },
)
