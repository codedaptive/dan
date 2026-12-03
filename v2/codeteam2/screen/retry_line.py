"""retry_line: Claude Code's API retry line, the status line just above the input box (SPEC-api-retry-wait §1.1)."""
import re

from .constants import PROMPT
from .plain import plain

# Both parts, in any case: `retrying in <time>` and `attempt <n>/<m>`, as in
# `API error · retrying in 2h · attempt 1/300`.
_RETRYING = re.compile(r"retrying in", re.I)
_ATTEMPT = re.compile(r"attempt \d+/\d+", re.I)


def _is_retry(line):
    """True when a plain line has both parts of the retry pattern, wherever it stands (api_error reads it too)."""
    return bool(_RETRYING.search(line) and _ATTEMPT.search(line))


def retry_line(text, last=15):
    """The retry line, stripped and at most 200 chars, when it is the status line of the last input box in the bottom
    `last` lines of a screen: the last non-blank line before the box's top rule. Claude Code draws that rule as a
    line of `─`, which may carry the session's name (`──── Orc-Smoke ─`), right before the `❯` line. The same text
    anywhere else (quoted in the conversation, inside an answer) is not the wait, so it gives None, as does a
    screen with no input box."""
    plains = [plain(x) for x in text.splitlines()][-last:]
    for i in range(len(plains) - 1, 0, -1):
        if plains[i].lstrip().startswith(PROMPT) and plains[i - 1].strip().startswith("─"):
            status = next((x for x in reversed(plains[:i - 1]) if x.strip()), "")
            return status.strip()[:200] if _is_retry(status) else None
    return None
