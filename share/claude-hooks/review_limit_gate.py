"""What the PreToolUse hook does with a counted review of a unit (SPEC-tatertot-stage4 §4.2)."""

# The lead's three-try limit (spec §4.2: "third FAIL: stop and return the findings to the coordinator").
REVIEW_FAIL_LIMIT = 3


def review_gate(fails: int, grants: int, spent: int) -> str:
    """"allow" under the limit; at it, "spend" while a coordinator's grant is unused (grants
    exceed spends), else "refuse"."""
    if fails < REVIEW_FAIL_LIMIT:
        return "allow"
    return "spend" if grants > spent else "refuse"
