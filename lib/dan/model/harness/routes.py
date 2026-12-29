from collections.abc import Collection, Mapping
from types import MappingProxyType

from .family_of import family_of
from .harness import Harness

CLI_NAMES = MappingProxyType({
    Harness.CLAUDE_CODE: "claude",
    Harness.CODEX: "codex",
    Harness.AGY: "agy",
    Harness.GROK: "grok",
})
ROUTES = MappingProxyType({
    "openai": (Harness.CLAUDE_CODE, Harness.CODEX),
    "anthropic": (Harness.CLAUDE_CODE,),
    "grok": (Harness.GROK,),
    "neon": (Harness.AGY,),
    "helium": (Harness.AGY,),
    "other": (Harness.CLAUDE_CODE, Harness.CODEX, Harness.AGY, Harness.GROK),
})
DEFAULT_NARROW = MappingProxyType({"other": (Harness.CLAUDE_CODE,)})


def allowed_harnesses(model: str, narrow: Mapping[str, Collection[Harness]]) -> tuple[Harness, ...]:
    family = family_of(model)
    key = family if family in ROUTES else "other"
    route = ROUTES[key]
    allowed = narrow.get(key, route)
    return tuple(harness for harness in route if harness in allowed)
