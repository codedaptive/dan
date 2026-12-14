"""staged_trees: the work trees a v5 lane's ledger stages as waiting, held or handed back (a WAIT_STAGE word)."""
from pathlib import Path

from dan.manifest.landing import landing as is_landing
from dan.model.patrol import WAIT_STAGE
from dan.policy.ledger import parse_rows, tree_tokens


def staged_trees(ports, t, lanes, held) -> frozenset[Path]:
    """The trees of every ledger row whose stage starts with one of v1's WAIT_STAGE words, on a team that lands with
    codeteam-land (v1.landing), for each lane not in held. A row is "name · stage · ids", as v1's lane_work reads it;
    its trees are ports.ledger.lead_paths of the name and its ids: the row's own lane's work-order or request trees (a v5.5 row
    with '-' maps to wo/<lane>/<name>, an agent-* row to its id), or a repo worktree named for it (moot fact
    5058d104). Any failure gives none: the caller's stalled line must not go quiet because this read broke."""
    try:
        if not is_landing(t):
            return frozenset()
        out = set()
        for n, r in lanes.items():
            if n in held:
                continue
            for name, stage, ids in ledger_rows(ports.files, ports.ledger.ledger_dir(t, n, r) / ".ledger.md"):
                if WAIT_STAGE.match(stage):
                    out.update(Path(p) for p in ports.ledger.lead_paths(t, n, [name, *tree_tokens(ids)]))
        return frozenset(out)
    except Exception:      # a patrol never fails on one check
        return frozenset()


def ledger_rows(files, led: Path) -> list[list[str]]:
    """The ledger's rows: lines that split on '·' into exactly three stripped parts; a missing or unreadable ledger
    has none."""
    try:
        return parse_rows(files.read_text(led, errors="ignore"))
    except OSError:
        return []
