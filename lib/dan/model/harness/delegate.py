from collections.abc import Collection, Mapping, Sequence
from dataclasses import replace

from .broken_rule import BrokenRule
from .family_of import family_of
from .harness import Harness
from .resolve import resolve
from .routes import allowed_harnesses
from .selection import Selection
from .setting import Setting


def _vendor(model: str) -> str | None:
    family = family_of(model)
    if family in ("neon", "helium"):
        return "agy"
    return family


def delegate(parent: Selection, helper: Sequence[Setting], narrow: Mapping[str, Collection[Harness]],
             available: Collection[Harness]) -> Selection | BrokenRule:
    model = next((s.model for s in reversed(helper) if s.model is not None), parent.model)
    vendor = _vendor(parent.model)
    if model == parent.model or (vendor is not None and vendor == _vendor(model)):
        result = resolve([Setting("parent", parent.harness, parent.model), *helper], narrow, available)
        if isinstance(result, Selection) and result.harness != parent.harness:
            return replace(result, peer=True)
        return result
    if vendor == "agy":
        return BrokenRule("neon-delegation", None, model, "Neon and Helium can delegate only to Neon or Helium")
    route = allowed_harnesses(model, {})
    sole = [Setting("route", route[0])] if len(route) == 1 else []
    result = resolve([*sole, *helper], narrow, available)
    return replace(result, peer=True) if isinstance(result, Selection) else result
