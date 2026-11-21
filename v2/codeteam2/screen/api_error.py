"""api_error: the last API error line at the bottom of a screen."""
import re

from .plain import plain

# Claude Code's own error lines (`⎿  API Error: 529 Overloaded`, usage-limit and credit notices), not
# a bare number that could appear in any conversation.
API_ERROR = re.compile(r"API Error|Request was rejected|usage limit reached|hit your (usage )?limit|"
                       r"credit balance is too low|credentials cooling down", re.I)


def api_error(text, last=15):
    """The last API error line in the bottom of a screen, or None."""
    for line in reversed([plain(x) for x in text.splitlines()][-last:]):
        if API_ERROR.search(line):
            return line.strip()[:200]
    return None
