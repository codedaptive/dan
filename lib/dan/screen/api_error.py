"""api_error: the last API error line at the bottom of a screen (SPEC-api-retry-wait §3.1)."""
import re

from .plain import plain
from .retry_line import _is_retry

# Claude Code's own error lines (`⎿  API Error: 529 Overloaded`, usage-limit and credit notices), not
# a bare number that could appear in any conversation. A line with the retry pattern (`API error · retrying in 2h ·
# attempt 1/300`) is a wait still in progress, or a quote of one, so it is never returned here, wherever it stands.
API_ERROR = re.compile(r"API Error|Request was rejected|usage limit reached|hit your (usage )?limit|"
                       r"credit balance is too low|credentials cooling down", re.I)


def api_error(text, last=15):
    """The last API error line in the bottom of a screen that does not have the retry pattern, or None."""
    for line in reversed([plain(x) for x in text.splitlines()][-last:]):
        if API_ERROR.search(line) and not _is_retry(line):
            return line.strip()[:200]
    return None
