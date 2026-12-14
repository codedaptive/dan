"""The milestone tag a task's subject starts with, shared by the exception rules and the summary."""
import re

# A milestone tag leads the subject: "M9: ...", "[M9] ...", "M9 G9 ...". "fix M9 later" carries none.
_TAG = re.compile(r"\[?(M\d+)(?:\]|:|\s|$)")


def milestone_tag(subject: str) -> str | None:
    """The milestone tag the subject starts with ("M9"), or None."""
    m = _TAG.match(subject)
    return m.group(1) if m else None
