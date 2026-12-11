"""rewrite_rulings: rule 5 in place. Removes rulings, names the owner as "the owner", rewords the jargon."""
import re

from export_agents.load_scrub_rules import ScrubRules
from export_agents.tracked_text import TrackedText

SENTENCE_START = re.compile(r"(?:^|[.!?][\"')*]*\s+)[*_\"(]*$")


def _owner(match: re.Match) -> str:
    return "The owner" if SENTENCE_START.search(match.string[: match.start()]) else "the owner"


def _keep_capital(replacement: str):
    def repl(match: re.Match) -> str:
        new = match.expand(replacement)
        word = match[0]
        # "Settled" -> "Decided", but an acronym ("ZUTs") keeps the replacement's own case.
        if len(word) > 1 and word[0].isupper() and word[1].islower():
            return new[:1].upper() + new[1:]
        return new
    return repl


def rewrite_rulings(content: TrackedText, rules: ScrubRules) -> list[int]:
    """Returns the line of each ruling removed (one drop note each); the rewordings leave no note."""
    removed = [line for pattern in rules.rulings for line in content.sub(pattern, "")]
    content.sub(rules.owner, _owner)
    for pattern, replacement in rules.jargon:
        content.sub(pattern, _keep_capital(replacement))
    return sorted(removed)
