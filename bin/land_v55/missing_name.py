from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# Each pattern's group is the missing item's name. rustc quotes it in backticks; a failure copied by hand may not, so
# the bare forms read the word after the error's own phrase. E0599 has its own phrase ("no method named", "no
# associated item named", "no function or associated item named", "no variant or associated item named"); the general
# form takes the first backticked name for E0425, E0433 and E0412.
_PATTERNS = (
    r"error\[E0599\]: no (?:method|(?:\w+ or )?associated item) named `?(\w+)",
    r"error\[E0(?:425|433|412)\]:[^`]*?`([^`]+)`",
    r"error\[E0(?:425|433|412)\]: cannot find \w+ (\w+)",
    r"error\[E0(?:425|433|412)\]: failed to resolve: use of undeclared (?:type|crate or module|module|crate) (\w+)",
    r"cannot import name ['\"]?(\w+)",
    r"has no attribute ['\"]?(\w+)",
)


def missing_name(failure: str) -> str | None:
    """The name of the item a G7 failure says cannot be found (SPEC v5.5 §8 step 3, "A failure that names a missing
    item"): rustc's E0425, E0433, E0412 or E0599, or Python's "cannot import name" or "has no attribute", with the name
    quoted or bare, anywhere in the text (with or without a leading `<path>:<line>`). None for any other failure."""
    for pattern in _PATTERNS:
        if found := host.re.search(pattern, failure):
            return found.group(1)
    return None
