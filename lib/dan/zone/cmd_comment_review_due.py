"""zone-tool comment-review-due: whether a week has passed since the last comment review."""
import datetime as dt
from pathlib import Path

# The mark of the last comment review at the worktree root; comment-review-done writes it.
from dan.zone.ports import local_time
from dan.zone.constants import REVIEW_MARK


def cmd_comment_review_due(args, *, ports):
    mark = Path(ports.git.root(str(ports.cwd))) / REVIEW_MARK
    if not ports.files.exists(mark):
        print("yes")
        return 0
    last = dt.datetime.fromisoformat(ports.files.read_text(mark).strip())
    due = local_time(ports.clock) - last >= dt.timedelta(days=7)
    print("yes" if due else f"no (last {last.date()})")
    return 0 if due else 1
