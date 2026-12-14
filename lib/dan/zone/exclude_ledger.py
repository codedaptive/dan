"""Keep the ledger files out of git through the common info/exclude."""
import sys
from pathlib import Path

from dan.model.errors import GitError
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
        path = Path(ports.git.git_path(str(root), "info/exclude"))
        if not path.is_absolute():
            path = root / path
        text = ports.files.read_text(path) if ports.files.exists(path) else ""
        have = set(text.splitlines())
        want = [f"/{n}" for n in (LEDGER, LEDGER_CLOSED) if f"/{n}" not in have]
        if not want:
            return
        ports.files.ensure_folder(path.parent)
        prefix = "\n" if text and not text.endswith("\n") else ""
        ports.files.append(path, prefix + "".join(w + "\n" for w in want))
    except (OSError, GitError) as e:
        print(f"zone-tool: could not update info/exclude for the ledger files: {e}", file=sys.stderr)
