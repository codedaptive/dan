"""Whether a CODETEAM_RIT_SELECTOR picks a test name."""
import re
import sys


def picks(selector: str, name: str) -> bool:
    """True when `selector` occurs literally and case-sensitively in `name` at a word start: the rule
    share/codeteam_rit_roots.py's rit_roots uses to find the roots a selector names."""
    return re.search(r"(?<![A-Za-z0-9_])" + re.escape(selector), name) is not None


if __name__ == "__main__":
    sys.exit(0 if picks(sys.argv[1], sys.stdin.read()) else 1)
