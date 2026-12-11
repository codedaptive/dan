"""zone-tool comment-review-done: mark the comment review done now."""
from zone_tool.cmd_comment_review_due import REVIEW_MARK
from zone_tool.now import now
from zone_tool.top import top


def cmd_comment_review_done(args):
    (top() / REVIEW_MARK).write_text(now().isoformat(timespec="seconds") + "\n")
    return 0
