"""staged_trees: the work trees a v5 lane's ledger stages as waiting, held or handed back (a WAIT_STAGE word)."""
from pathlib import Path


def staged_trees(v1, t, lanes, held) -> frozenset[Path]:
    """The trees of every ledger row whose stage starts with one of v1's WAIT_STAGE words, on a team that lands with
    codeteam-land (v1.landing), for each lane not in held. A row is "name · stage · ids", as v1's lane_work reads it;
    its trees are v1._lead_paths of the name and its ids: the row's own lane's work-order or request trees (a v5.5 row
    with '-' maps to wo/<lane>/<name>, an agent-* row to its id), or a repo worktree named for it (moot fact
    5058d104). Any failure gives none: the caller's stalled line must not go quiet because this read broke."""
    try:
        if not v1.landing(t):
            return frozenset()
        out = set()
        for n, r in lanes.items():
            if n in held:
                continue
            for name, stage, ids in _rows(v1.lane_ledger_dir(t, n, r) / ".ledger.md"):
                if v1.WAIT_STAGE.match(stage):
                    out.update(Path(p) for p in v1._lead_paths(t, n, [name] + [w for w in ids.split(",")
                                                                                if w and w != "-"]))
        return frozenset(out)
    except Exception:      # a patrol never fails on one check
        return frozenset()


def _rows(led: Path) -> list[list[str]]:
    """The ledger's rows: lines that split on '·' into exactly three stripped parts; a missing or unreadable ledger
    has none."""
    try:
        lines = led.read_text(errors="ignore").splitlines()
    except OSError:
        return []
    return [parts for parts in ([x.strip() for x in line.split("·")] for line in lines) if len(parts) == 3]
