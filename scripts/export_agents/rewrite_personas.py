"""rewrite_personas: rule 7's rewording. Name prefixes and persona words with a shipped name become that name."""
import re

from export_agents.load_scrub_rules import ScrubRules
from export_agents.persona_pattern import persona_pattern
from export_agents.tracked_text import TrackedText


def rewrite_personas(content: TrackedText, personas: dict[str, str | None], rules: ScrubRules) -> None:
    """Persona words mapped to None stay in place for the drop step to find."""
    for pattern, replacement in rules.prefixes:
        content.sub(pattern, replacement)
    pattern = persona_pattern(tuple(personas))
    if pattern:
        content.sub(pattern, lambda m: personas[_key(m[0])] or m[0])


def _key(found: str) -> str:
    """The persona word as the dict holds it: "Adams (comments)" -> "adams-comments"."""
    return re.sub(r"[\s()]+", "-", found.lower()).strip("-")
