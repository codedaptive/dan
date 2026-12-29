"""Planned legs with at most one cargo leg for each package."""


def cargo_legs_merged(runs: list[tuple], planned: list[str]) -> list[tuple]:
    targets = {}
    for run in runs:
        if run[0] == "cargo":
            targets.setdefault(run[1], set()).update(run[2])
    merged = []
    for run in runs:
        if run[0] != "cargo":
            merged.append(run)
        elif (names := targets.pop(run[1], None)) and run[1] not in planned:
            merged.append(("cargo", run[1], tuple(sorted(names))))
    return merged
