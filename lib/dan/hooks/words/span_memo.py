import heapq
from itertools import count

_Heredoc = tuple[int, str, bool, bool]
_Place = tuple[int, bool, bool, bool]
_Read = tuple[list[str], int, list[_Heredoc], bool]


class SpanMemo:
    """The reads dollar_span keeps for one line. Callers pass and get offsets into the line, with the line's length;
    inside, each offset is its distance from the line's end, so cutting text before a read leaves it valid."""

    def __init__(self) -> None:
        self.cuts = 0
        self._kept: dict[tuple, _Read] = {}
        self._farthest: list[tuple[int, int, tuple]] = []
        self._serial = count()

    def recall(self, length: int, place: _Place, held: list[_Heredoc] | None) -> _Read | None:
        """The read kept for `place` under the pending here-docs `held` (None: under any), or None."""
        kept = self._kept.get(_key(length, place, held))
        if kept is None:
            return None
        found, end, heredocs, joins = kept
        return found, length - end, _mirrored(length, heredocs), joins

    def keep(self, length: int, place: _Place, held: list[_Heredoc] | None, read: _Read) -> None:
        """Keeps `read` (its spans, where it ended, its here-docs and its joins flag) for recall()."""
        key = _key(length, place, held)
        found, end, heredocs, joins = read
        self._kept[key] = found, length - end, _mirrored(length, heredocs), joins
        first = min([place[0], *(heredoc[0] for heredoc in held or ())])
        heapq.heappush(self._farthest, (first - length, next(self._serial), key))

    def cut(self, length: int, at: int) -> None:
        """Counts a cut at `at` in the line, `length` long after it, and drops each read whose place or held here-docs
        start before the cut. The heap has the farthest from the end first, so only dropped reads are visited."""
        self.cuts += 1
        while self._farthest and self._farthest[0][0] < at - length:
            self._kept.pop(heapq.heappop(self._farthest)[2], None)


def _key(length: int, place: _Place, held: list[_Heredoc] | None) -> tuple:
    return (length - place[0], *place[1:]), None if held is None else tuple(_mirrored(length, held))


def _mirrored(length: int, heredocs: list[_Heredoc]) -> list[_Heredoc]:
    """`heredocs` with each offset turned into its distance from the end, or each distance into its offset."""
    return [(length - at, word, literal, dash) for at, word, literal, dash in heredocs]
