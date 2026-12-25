"""ledgered_trees: the work trees that any row of a lane's ledger names."""
import errno
from pathlib import Path

from dan.manifest.landing import landing as is_landing
from dan.policy.ledger import parse_rows, tree_tokens


def ledgered_trees(ports, t, lanes) -> frozenset[Path]:
    """The trees of every ledger row, whatever its stage, in every lane; none on a team that does not land with
    codeteam-land. A missing ledger has no rows; any other failure raises."""
    if not is_landing(t):
        return frozenset()
    return frozenset(
        Path(p)
        for n, r in lanes.items()
        for name, _stage, ids in _rows(ports.files, ports.ledger.ledger_dir(t, n, r) / ".ledger.md")
        for p in ports.ledger.lead_paths(t, n, [name, *tree_tokens(ids)])
    )


def _rows(files, led: Path) -> list[list[str]]:
    try:
        return parse_rows(files.read_text(led, errors="ignore"))
    except OSError as e:
        if e.errno in (errno.ENOENT, errno.ENOTDIR):
            return []
        raise
