"""Keep the ledger files out of git through the common info/exclude."""
import sys

from dan.model.errors import GitError
from dan.paths.write_excluded import write_excluded
from dan.zone.read_ledger import LEDGER

# The log of a lane's closed requests beside its ledger, kept out of git with it.
LEDGER_CLOSED = ".ledger-closed"


def exclude_ledger(root, *, ports):
    """Append missing /.ledger.md and /.ledger-closed entries to the common info/exclude (shared
    by every linked worktree), so `git add -A` does not stage them for push-up to refuse.
    Outside a work tree, return quietly without writing; update failures warn."""
    try:
        try:
            if not ports.git.inside_worktree(str(root)):
                return
        except GitError:
            return
        write_excluded(ports.files, ports.git, root, ["/" + LEDGER, "/" + LEDGER_CLOSED])
    except (OSError, GitError) as e:
        print(f"zone-tool: could not update info/exclude for the ledger files: {e}", file=sys.stderr)
