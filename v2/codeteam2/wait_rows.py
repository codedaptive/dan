"""The ledger rows the patrol never judges or counts: those whose stage starts with a v1.WAIT_STAGE word, on every
team."""


def wait_rows(rows) -> set:
    """The names of the ledger rows (v1.lane_states' rows: name, stage, tree tokens) whose stage matches
    v1.WAIT_STAGE."""
    from codeteam2.program import v1
    return {name for name, stage, _ in rows if v1.WAIT_STAGE.match(stage)}
