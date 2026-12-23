from collections.abc import Collection, Mapping
from types import MappingProxyType

from .family_of import family_of
from .harness import Harness

ROUTES = MappingProxyType({
    "openai": (Harness.CLAUDE_CODE, Harness.CODEX),
    "neon": (Harness.AGY,),
    "helium": (Harness.AGY,),
    "other": (Harness.CLAUDE_CODE, Harness.CODEX, Harness.AGY, Harness.GROK),
})


def allowed_harnesses(model: str, narrow: Mapping[str, Collection[Harness]]) -> tuple[Harness, ...]:
    key = family_of(model) or "other"
    route = ROUTES[key]
    allowed = narrow.get(key, route)
    return tuple(harness for harness in route if harness in allowed)
