from collections.abc import Collection, Mapping, Sequence

from .broken_rule import BrokenRule
from .harness import Harness
from .routes import CLI_NAMES, DEFAULT_NARROW, allowed_harnesses
from .selection import Selection
from .setting import Setting


def resolve(settings: Sequence[Setting], narrow: Mapping[str, Collection[Harness]],
            available: Collection[Harness]) -> Selection | BrokenRule:
    harness = next((s.harness for s in reversed(settings) if s.harness is not None), Harness.CLAUDE_CODE)
    model = next((s.model for s in reversed(settings) if s.model is not None), None)
    if model is None:
        return BrokenRule("no-model", harness, None, "No setting names a model")
    if harness not in allowed_harnesses(model, {}):
        return BrokenRule("route", harness, model, f"{model} cannot run on {harness}")
    if harness not in allowed_harnesses(model, narrow):
        return BrokenRule("manifest-narrow", harness, model, f"Manifest excludes {harness} for {model}")
    if harness not in allowed_harnesses(model, {**DEFAULT_NARROW, **narrow}):
        return BrokenRule("manifest-narrow", harness, model, f"Default narrow excludes {harness} for {model}")
    if harness not in available:
        return BrokenRule("harness-unavailable", harness, model, f"The {CLI_NAMES[harness]} CLI is unavailable")
    return Selection(harness, model)
