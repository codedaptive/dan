"""Test a batch once and bisect it only on a failure (rule 13, Bob 2026-11-17; D554, creator #4628).

Rule 13: "Integration and validation runs cover a group ... A failure in a batch is sent back to the zone that owns
the failing code; the rest of the batch stands." queue-run tests every ready entry together; a failing batch splits in
two halves in queue order, the first half is tested (and lands) before the second, and an entry that fails alone is
sent back. Each group is tested on integration's tip, so a half that landed first is not part of the second's test.
"""

from collections.abc import Callable
from typing import TypeVar

Item = TypeVar("Item")


def bisect_batch(batch: list[Item], test: Callable[[list[Item]], tuple[bool, list[Item]]],
                 land: Callable[[list[Item]], bool], send_back: Callable[[Item], None]) -> bool:
    """test(items) gives (passed, kept): kept are the items it could test (an entry whose merge conflicts was sent
    back by test itself). A passing group lands; a failing one of a single item is sent back; any other failing group
    is bisected. False only when a land returns False, which stops everything after it."""
    if not batch:
        return True
    passed, kept = test(batch)
    if not kept:
        return True
    if passed:
        return land(kept)
    if len(kept) == 1:
        send_back(kept[0])
        return True
    half = len(kept) // 2
    return (bisect_batch(kept[:half], test, land, send_back)
            and bisect_batch(kept[half:], test, land, send_back))
