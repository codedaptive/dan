"""The open requests of a lane's ledger, as [name, stage, worktrees] rows."""
# A lane's ledger of open requests at the worktree root, kept out of git.
LEDGER = ".ledger.md"


def read_ledger(root, *, ports):
    path = root / LEDGER
    rows = []
    if ports.files.exists(path):
        for line in ports.files.read_text(path).splitlines():
            parts = [p.strip() for p in line.split("·")]
            if len(parts) == 3:
                rows.append(parts)
    return rows
