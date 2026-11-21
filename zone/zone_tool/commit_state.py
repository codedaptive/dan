"""Start-of-run cleanliness, judged apart from the code hash's exclusions: (commit, clean)."""
import os
import subprocess
from pathlib import Path

from codeteam_jj_folder_sparse import jj_folder_sparse
from codeteam_jj_seen_changes import jj_seen_changes

from zone_tool.cmd_comment_review_due import REVIEW_MARK
from zone_tool.exclude_ledger import LEDGER_CLOSED
from zone_tool.git import git
from zone_tool.read_ledger import LEDGER
from zone_tool.record_path import RECORD


def commit_state(root: Path) -> tuple[str | None, bool]:
    """Judge start-of-run cleanliness independently of the code hash's exclusions: (commit, clean).

    The commit is git HEAD; in a colocated jj workspace that is jj's @-, the commit landing's Stage 2 reads. No HEAD
    gives (None, False). In a plain git worktree, clean means git status shows no tracked change and no untracked
    file. In a jj workspace, clean means the same over only the paths jj's working copy sees (jj_seen_changes): files
    outside the sparse paths, which git reports deleted, and untracked cargo-target/ output do not count. jj is only
    asked for its sparse paths, never to snapshot. In both, the run's own files (the test record and names starting
    .test-record, the ledger and its closed mark, the review mark) and .codegraph/ never count as untracked."""
    try:
        commit = git("rev-parse", "--verify", "HEAD^{commit}", cwd=root).strip()
    except subprocess.CalledProcessError:
        return None, False
    tracked = git("status", "--porcelain", "--untracked-files=no", cwd=root)
    untracked = git("ls-files", "--others", "--exclude-standard", "-z", cwd=root).split("\0")
    sparse = jj_folder_sparse(root, os.environ)
    if sparse is not None:
        tracked, untracked = jj_seen_changes(root, sparse, untracked, git)
    skip = {RECORD, LEDGER, LEDGER_CLOSED, REVIEW_MARK}
    # The CodeGraph server writes .codegraph/.gitignore into every worktree; it is no part of the code (D515).
    return commit, not tracked and not any(
        u and Path(u).name not in skip and not Path(u).name.startswith(".test-record")
        and Path(u).parts[0] != ".codegraph" for u in untracked)
