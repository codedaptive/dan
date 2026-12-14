"""The code as it stands: HEAD's tree with every staged and unstaged change, and the untracked files; changes to
ZONE_HASH_IGNORE names and `.test-record*` files, and untracked bookkeeping files, are left out."""
from pathlib import Path

from dan.model.errors import GitError
from dan.zone.constants import REVIEW_MARK
from dan.zone.exclude_ledger import LEDGER_CLOSED
from dan.zone.read_ledger import LEDGER
from dan.zone.record_path import RECORD


def snapshot(root, *, ports):
    """The code as it stands: the tree that HEAD plus every staged and unstaged change makes, and the untracked
    files (it is the content, not the commit: 2026-10-23). A ZONE_HASH_IGNORE name (default Package.resolved) or
    `.test-record*` file that HEAD holds keeps HEAD's content in the tree, and one HEAD does not hold is left out.
    Untracked files leave out those names, every `.test-record*` name, the ledger, its closed mark and the review
    mark: writing a record must not change the code it records."""
    ignore = ports.env.get("ZONE_HASH_IGNORE", "Package.resolved").split()
    globs = tuple(f":(glob)**/{g}" for g in [*ignore, ".test-record*"])
    try:
        tree = ports.git.snapshot_tree(str(root), tracked_only=True, keep_head=globs)
    except GitError as error:
        raise SystemExit(f"zone-tool: git write-tree failed: {error.stderr.decode().strip()}") from error
    untracked = ports.git.files(str(root), untracked=True)
    # LEDGER_CLOSED too: a repo that tracks it or does not exclude it must not churn the hash on close.
    skip = {RECORD, LEDGER, LEDGER_CLOSED, REVIEW_MARK, *ignore}
    untracked = sorted(u for u in untracked if u and Path(u).name not in skip and not Path(u).name.startswith(".test-record"))
    return tree, untracked
