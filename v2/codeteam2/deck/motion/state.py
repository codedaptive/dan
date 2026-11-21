"""The motion state kept between frames: flash deadlines, gauges and the styles on screen."""
from ._span import _Span
from .cells import Cell
from .gauge import _BLOCKS, _NUMBER, Gauge

# Mail stays noticeable across a short refresh interval, but does not keep shouting after arrival.
FLASH_S = 2.0


def _reading(text: str) -> tuple[str, float] | None:
    if text and not set(text) - {"▰", "▱"}:
        return "pips", text.count("▰") / len(text)
    if text.startswith("▕") and text.endswith("▏") and len(text) > 2:
        return "bar", sum(_BLOCKS.index(ch) + 1 for ch in text[1:-1] if ch in _BLOCKS) / ((len(text) - 2) * 8)
    if match := _NUMBER.search(text):
        return "number", float(match[0])
    return None


def _gauge(parts: list[Cell], previous: Gauge | None) -> Gauge | None:
    text = "".join(p[2] for p in parts)
    reading = _reading(text)
    if reading is None:
        return None
    kind, value = reading
    colour = next((p[3] for p in parts if p[3] and "faint" not in p[3].split()), "faint")
    if previous is None or previous.kind != kind:
        return Gauge(text, colour, value, kind, value, value)
    if previous.target == value:
        previous.text, previous.colour, previous.painted = text, colour, None
        return previous
    return Gauge(text, colour, value, kind, previous.shown, previous.shown)


class State:
    """Refresh-time targets, arrival deadlines and the styles actually shown on screen."""

    def __init__(self) -> None:
        self.flash_until = {}
        self._gauges = {}
        self._cells = None
        self._spans = []
        self._drawn = {}

    def arrived(self, snap: dict, prev_max_ids: dict, t: float) -> set[tuple[str, int]]:
        self.flash_until = {key: until for key, until in self.flash_until.items() if t < until}
        for team in snap.get("teams") or []:
            name = team.get("name")
            if name not in prev_max_ids:
                continue
            for message in (team.get("messages") or {}).get("last") or []:
                if message["id"] > prev_max_ids[name]:
                    self.flash_until.setdefault((name, message["id"]), t + FLASH_S)
        return set(self.flash_until)

    def retarget(self, tagged: list[Cell]) -> None:
        groups = {}
        for cell in tagged:
            key = dict(cell[4]).get("ease")
            if key:
                groups.setdefault(key, []).append(cell)
        self._gauges = {key: gauge for key, parts in groups.items()
                        if (gauge := _gauge(parts, self._gauges.get(key))) is not None}
        offsets = dict.fromkeys(groups, 0)
        self._spans = []
        for y, x, text, colour, effects in tagged:
            effects = dict(effects)
            key = effects.get("ease")
            self._spans.append(_Span(y, x, text, colour, effects, self._gauges.get(key), offsets.get(key, 0)))
            if key:
                offsets[key] += len(text)
        self._cells, self._drawn = tagged, {}
