"""The ledger rows the patrol never judges or counts: those whose stage starts with a WAIT_STAGE word, on every
team."""
from dan.model.patrol import WAIT_STAGE


def wait_rows(rows) -> set:
    """The names of the ledger rows (v1.lane_states' rows: name, stage, tree tokens) whose stage matches
    WAIT_STAGE."""
    return {name for name, stage, _ in rows if WAIT_STAGE.match(stage)}
