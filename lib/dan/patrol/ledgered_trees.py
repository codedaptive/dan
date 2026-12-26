"""ledgered_trees: the work trees that any row of a lane's ledger names."""
from pathlib import Path

from .row_trees import row_trees


def ledgered_trees(ports, t, lanes) -> frozenset[Path] | None:
    """The trees of every ledger row, whatever its stage, in every lane; none on a team that does not land with
    codeteam-land. A missing ledger has no rows; any other failure gives None."""
    try:
        return row_trees(ports, t, lanes, strict=True)
    except Exception:
        return None
