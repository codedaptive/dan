"""Keep the ledger files out of git through the common info/exclude."""
import subprocess
import sys
from pathlib import Path

from zone_tool.git import git
from zone_tool.read_ledger import LEDGER

# The log of a lane's closed requests beside its ledger, kept out of git with it.
LEDGER_CLOSED = ".ledger-closed"


def exclude_ledger(root):
    """Append missing /.ledger.md and /.ledger-closed entries to the common info/exclude (shared
    by every linked worktree), so `git add -A` does not stage them for push-up to refuse.
    Outside a work tree, return quietly without writing; update failures warn."""
    try:
        try:
            if git("rev-parse", "--is-inside-work-tree", cwd=root).strip() != "true":
                return
        except subprocess.CalledProcessError:
            return
        path = Path(git("rev-parse", "--git-path", "info/exclude", cwd=root).strip())
        if not path.is_absolute():
            path = root / path
        text = path.read_text() if path.exists() else ""
        have = set(text.splitlines())
        want = [f"/{n}" for n in (LEDGER, LEDGER_CLOSED) if f"/{n}" not in have]
        if not want:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a") as f:
            if text and not text.endswith("\n"):
                f.write("\n")
            f.write("".join(w + "\n" for w in want))
    except (OSError, subprocess.CalledProcessError) as e:
        print(f"zone-tool: could not update info/exclude for the ledger files: {e}", file=sys.stderr)
