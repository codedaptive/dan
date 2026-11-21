# pending_recheck: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

# ---------------------------------------------------------------- recheck overlapping landings


def pending_recheck(rows: list[dict]) -> int | None:
    return next((i for i, row in enumerate(rows) if "done" not in row), None)
