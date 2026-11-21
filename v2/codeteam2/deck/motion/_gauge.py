"""A gauge (pips, an eighth-block bar or a number) easing from its shown value to its target over EASE_FRAMES."""
from dataclasses import dataclass, field
import math
import re

from .cells import Cell

# Six frames per second make a moving head readable without spending the collection budget on layout.
FPS = 6
# Four linear steps settle a gauge in two thirds of a second at six fps.
EASE_FRAMES = 4

_BLOCKS = "▏▎▍▌▋▊▉█"
_NUMBER = re.compile(r"\d+(?:\.\d+)?")


@dataclass
class _Gauge:
    text: str
    colour: str | None
    target: float
    kind: str
    shown: float
    origin: float
    started: float | None = None
    painted: float | None = None
    styles: list = field(default_factory=list)

    def at(self, t: float) -> list:
        if self.shown != self.target:
            if self.started is None:
                self.started = t
            step = min(EASE_FRAMES, max(0, math.floor((t - self.started) * FPS + 1e-5)))
            self.shown = self.origin + (self.target - self.origin) * step / EASE_FRAMES
        if self.painted == self.shown:
            return self.styles
        self.painted = self.shown
        self.styles = self._styles()
        return self.styles

    def _styles(self) -> list:
        if self.kind == "number":
            match = _NUMBER.search(self.text)
            precision = len(match[0].partition(".")[2])
            number = f"{self.shown:.{precision}f}"
            text = (self.text[:match.start()].lstrip() + number + self.text[match.end():]).rjust(len(self.text))
            return [(ch, self.colour) for ch in text[-len(self.text):]]
        if self.kind == "pips":
            on = round(self.shown * len(self.text))
            return [("▰", self.colour)] * on + [("▱", "faint")] * (len(self.text) - on)
        steps = round(self.shown * (len(self.text) - 2) * 8)
        full, part = divmod(steps, 8)
        inner = ("█" * full + (_BLOCKS[part - 1] if part else "")).ljust(len(self.text) - 2)
        return ([("▕", "faint")] + [(ch, "faint" if ch == " " else self.colour) for ch in inner]
                + [("▏", "faint")])


def _reading(text: str) -> tuple[str, float] | None:
    if text and not set(text) - {"▰", "▱"}:
        return "pips", text.count("▰") / len(text)
    if text.startswith("▕") and text.endswith("▏") and len(text) > 2:
        return "bar", sum(_BLOCKS.index(ch) + 1 for ch in text[1:-1] if ch in _BLOCKS) / ((len(text) - 2) * 8)
    if match := _NUMBER.search(text):
        return "number", float(match[0])
    return None


def _gauge(parts: list[Cell], previous: _Gauge | None) -> _Gauge | None:
    text = "".join(p[2] for p in parts)
    reading = _reading(text)
    if reading is None:
        return None
    kind, value = reading
    colour = next((p[3] for p in parts if p[3] and "faint" not in p[3].split()), "faint")
    if previous is None or previous.kind != kind:
        return _Gauge(text, colour, value, kind, value, value)
    if previous.target == value:
        previous.text, previous.colour, previous.painted = text, colour, None
        return previous
    return _Gauge(text, colour, value, kind, previous.shown, previous.shown)
