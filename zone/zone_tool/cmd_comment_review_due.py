"""zone-tool comment-review-due: whether a week has passed since the last comment review."""
import datetime as dt

from zone_tool.now import now
from zone_tool.top import top

# The mark of the last comment review at the worktree root; comment-review-done writes it.
REVIEW_MARK = ".comment-review"


def cmd_comment_review_due(args):
    mark = top() / REVIEW_MARK
    if not mark.exists():
        print("yes")
        return 0
    last = dt.datetime.fromisoformat(mark.read_text().strip())
    due = now() - last >= dt.timedelta(days=7)
    print("yes" if due else f"no (last {last.date()})")
    return 0 if due else 1
