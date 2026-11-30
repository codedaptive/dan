"""The ccjin level that proves a D281 group (ccjin_level)."""

# SPEC-tatertot-stage5 section 1: the unit level holds the ZUTs, zone the ZITs, validation the drive.
_LEVELS = {"unit": "unit", "integration": "zone", "validation": "validation"}


def ccjin_level(group: str) -> str:
    """The ccjin level for group (test_group): unit -> unit, integration -> zone, validation -> validation; any
    other group is passed to ccjin as it is."""
    return _LEVELS.get(group, group)
