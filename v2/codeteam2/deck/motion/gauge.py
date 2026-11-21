"""Gauge: a gauge (pips, an eighth-block bar or a number) easing from its shown value to its target over EASE_FRAMES."""
from dataclasses import dataclass, field
import math
import re

# Six frames per second make a moving head readable without spending the collection budget on layout.
FPS = 6
# Four linear steps settle a gauge in two thirds of a second at six fps.
EASE_FRAMES = 4

_BLOCKS = "▏▎▍▌▋▊▉█"
_NUMBER = re.compile(r"\d+(?:\.\d+)?")


@dataclass
class Gauge:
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
