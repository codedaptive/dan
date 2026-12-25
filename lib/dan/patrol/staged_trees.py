"""staged_trees: the work trees a v5 lane's ledger stages as waiting, held or handed back (a WAIT_STAGE word)."""
from pathlib import Path

from dan.model.patrol import WAIT_STAGE

from .row_trees import row_trees


def staged_trees(ports, t, lanes, held) -> frozenset[Path]:
    """The trees of every ledger row whose stage starts with one of v1's WAIT_STAGE words, on a team that lands with
    codeteam-land (v1.landing), for each lane not in held. A row is "name · stage · ids", as v1's lane_work reads it;
    its trees are ports.ledger.lead_paths of the name and its ids: the row's own lane's work-order or request trees (a v5.5 row
    with '-' maps to wo/<lane>/<name>, an agent-* row to its id), or a repo worktree named for it (moot fact
    5058d104). Any failure gives none: the caller's stalled line must not go quiet because this read broke."""
    try:
        return row_trees(ports, t, lanes, held=held, stage=WAIT_STAGE.match)
    except Exception:
        return frozenset()
