"""Whether a unit has used its change reviews (SPEC-tatertot-stage4 §4.2)."""

# The lead's three-try limit (spec §4.2: "third FAIL: stop and return the findings to the coordinator").
REVIEW_FAIL_LIMIT = 3


def unit_closed(reviews, unit, grants: int) -> bool:
    """True when the unit's own-review FAILs reach the limit plus its grants. Join and resume
    reviews never count: they review lines the unit was not asked to redo."""
    fails = sum(1 for r in reviews if isinstance(r, dict) and r.get("unit") == unit
                and r.get("review") == "unit" and r.get("verdict") == "FAIL")
    return fails >= REVIEW_FAIL_LIMIT + grants
