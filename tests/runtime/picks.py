"""Whether a CODETEAM_RIT_SELECTOR picks a test name."""
import re


def picks(selector: str, name: str) -> bool:
    """True when `selector` occurs literally and case-sensitively in `name` at a word start: the rule
    dan.integration.rit_roots's rit_roots uses to find the roots a selector names."""
    return re.search(r"(?<![A-Za-z0-9_])" + re.escape(selector), name) is not None
