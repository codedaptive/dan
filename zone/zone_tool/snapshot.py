"""The code as it stands: HEAD's tree with every staged and unstaged change, and the untracked files; changes to
ZONE_HASH_IGNORE names and `.test-record*` files, and untracked bookkeeping files, are left out."""
import os
import subprocess
from pathlib import Path

from zone_tool.cmd_comment_review_due import REVIEW_MARK
from zone_tool.exclude_ledger import LEDGER_CLOSED
from zone_tool.git import git
from zone_tool.read_ledger import LEDGER
from zone_tool.record_path import RECORD


def snapshot(root):
    """The code as it stands: the tree that HEAD plus every staged and unstaged change makes, and the untracked
    files (it is the content, not the commit: 2026-10-23). A ZONE_HASH_IGNORE name (default Package.resolved) or
    `.test-record*` file that HEAD holds keeps HEAD's content in the tree, and one HEAD does not hold is left out.
    Untracked files leave out those names, every `.test-record*` name, the ledger, its closed mark and the review
    mark: writing a record must not change the code it records."""
    import tempfile, shutil
    ignore = os.environ.get("ZONE_HASH_IGNORE", "Package.resolved").split()
    globs = [f":(glob)**/{g}" for g in [*ignore, ".test-record*"]]
    idx = Path(git("rev-parse", "--git-path", "index", cwd=root).strip())
    if not idx.is_absolute():
        idx = root / idx
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "index"
        if idx.exists():
            shutil.copy2(idx, tmp)          # keeps the stat cache: only changed files are hashed
        env = dict(os.environ, GIT_INDEX_FILE=str(tmp))
        run = lambda *a: subprocess.run(["git", *a], cwd=root, env=env, capture_output=True, text=True)
        run("add", "-u", "--", ".")
        run("reset", "-q", "HEAD", "--", *globs)   # a build's lockfile churn and a test record are not code changes
        tree = run("write-tree")
        if tree.returncode != 0:
            raise SystemExit(f"zone-tool: git write-tree failed: {tree.stderr.strip()}")
    untracked = git("ls-files", "--others", "--exclude-standard", "-z", cwd=root).split("\0")
    # LEDGER_CLOSED too: a repo that tracks it or does not exclude it must not churn the hash on close.
    skip = {RECORD, LEDGER, LEDGER_CLOSED, REVIEW_MARK, *ignore}
    untracked = sorted(u for u in untracked if u and Path(u).name not in skip and not Path(u).name.startswith(".test-record"))
    return tree.stdout.strip(), untracked
