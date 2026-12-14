"""zone-tool comment-review-done: mark the comment review done now."""
from pathlib import Path

from dan.zone.ports import local_time
from dan.zone.constants import REVIEW_MARK


def cmd_comment_review_done(args, *, ports):
    ports.files.write_atomic(Path(ports.git.root(str(ports.cwd))) / REVIEW_MARK, local_time(ports.clock).isoformat(timespec="seconds") + "\n")
    return 0
