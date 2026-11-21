"""The motion state kept between frames: flash deadlines, gauges and the styles on screen."""
from ._gauge import _gauge
from ._span import _Span
from .cells import Cell

# Mail stays noticeable across a short refresh interval, but does not keep shouting after arrival.
FLASH_S = 2.0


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
