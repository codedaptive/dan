"""One tagged segment on screen: its effects, its gauge, and the styles it last painted."""
from dataclasses import dataclass
import math

from ._gauge import _Gauge

# Two dark frames mark the sweep's restart, so even a one-cell job visibly cycles.
_HEAD_GAP_FRAMES = 2


@dataclass
class _Span:
    y: int
    x: int
    text: str
    colour: str | None
    effects: dict
    gauge: _Gauge | None
    offset: int
    head_length: int = 0
    stamp: tuple | None = None
    shades: tuple = ()

    def __post_init__(self) -> None:
        self.head_length = len(self.text) if {"sweep", "flow"}.intersection(self.effects) else 0
        if "pulse" in self.effects:
            # Precompute the pulse's three styles once, not on every frame or cell.
            modifiers = [w for w in (self.colour or "").split() if w not in {"green", "pulse2", "pulse3"}]
            self.shades = tuple(" ".join([word, *modifiers]) for word in ("green", "pulse2", "pulse3"))

    def paint(self, t: float, tick: int, shade: int, flash_until: dict) -> list | None:
        flash = t < flash_until.get(self.effects.get("flash"), -math.inf)
        head = tick % (self.head_length + _HEAD_GAP_FRAMES) if self.head_length else -1
        styles = self.gauge.at(t)[self.offset:self.offset + len(self.text)] if self.gauge else None
        stamp = (flash, head, shade * bool(self.shades), self.gauge.shown if self.gauge else None)
        if stamp == self.stamp:
            return None
        self.stamp = stamp
        if styles is None:
            colour = self.shades[shade] if self.shades else self.colour
            styles = [(ch, colour) for ch in self.text]
        if 0 <= head < len(styles):
            styles[head] = (styles[head][0], "sky bold")
        if flash:
            styles = [(ch, "amber bold") for ch, _ in styles]
        return styles
