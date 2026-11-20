"""The unit and review kind a change-reviewer brief names (SPEC-tatertot-stage4 §4.2).

A brief carries `Unit: <name>` and, for a review after a join conflict or on a resumed request,
`Review: join` or `Review: resume`. review-limit.py counts FAILs per unit from these fields.
Lines are matched one at a time, so an empty `Unit:` never takes its name from the next line.
"""
import re

UNIT_LINE = re.compile(r"^\s*Unit:\s*(.*?)\s*$")
REVIEW_LINE = re.compile(r"^\s*Review:\s*(join|resume)\s*$", re.IGNORECASE)


def review_brief(prompt: str) -> tuple[str | None, str]:
    """(unit, review): the first `Unit:` line's name, None when absent or empty; "join" or
    "resume" from a `Review:` line, else "unit" (a review of the unit's own work)."""
    lines = prompt.splitlines()
    unit = next((m.group(1) for m in map(UNIT_LINE.match, lines) if m), None)
    review = next((m.group(1).lower() for m in map(REVIEW_LINE.match, lines) if m), "unit")
    return unit or None, review
