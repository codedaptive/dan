from collections.abc import Collection, Mapping, Sequence
from dataclasses import replace

from .broken_rule import BrokenRule
from .family_of import family_of
from .harness import Harness
from .resolve import resolve
from .selection import Selection
from .setting import Setting


def _vendor(model: str) -> str:
    family = family_of(model)
    return "agy" if family in ("neon", "helium") else family or "other"


def delegate(parent: Selection, helper: Sequence[Setting], narrow: Mapping[str, Collection[Harness]],
             available: Collection[Harness]) -> Selection | BrokenRule:
    model = next((s.model for s in reversed(helper) if s.model is not None), parent.model)
    vendor = _vendor(parent.model)
    if vendor == _vendor(model):
        return resolve([Setting("parent", parent.harness, parent.model), *helper], narrow, available)
    if vendor == "agy":
        return BrokenRule("neon-delegation", None, model, "Neon and Helium can delegate only to Neon or Helium")
    result = resolve(helper, narrow, available)
    return replace(result, peer=True) if isinstance(result, Selection) else result
