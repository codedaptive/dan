from collections.abc import Collection, Mapping

from .broken_rule import BrokenRule
from .harness import Harness
from .routes import allowed_harnesses
from .selection import Selection


def fallback(selection: Selection, narrow: Mapping[str, Collection[Harness]],
             available: Collection[Harness]) -> Selection | BrokenRule:
    for harness in allowed_harnesses(selection.model, {"other": (Harness.CLAUDE_CODE,), **narrow}):
        if harness != selection.harness and harness in available:
            return Selection(harness, selection.model)
    return BrokenRule("no-allowed-harness", None, selection.model, "No alternative harness is available")
