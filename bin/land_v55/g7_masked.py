from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def g7_masked(team: Team, folder: Path, rec: dict, failures: list[str]) -> bool:
    """Whether the G7 run a batch failed may hide the result of the members that did not fail (`rec`, landed again):
    a failure's path is in no zone, or its zone is one G7 tests for them (reach over rec["changed"] from rec["base"]).
    The failing tests' steps then tested them too, and a step's failure can hide theirs: the same test failing for
    two squashes shows once, and a step that dies on collection runs none of its tests."""
    owners = {host.owning_zone(team.zones, failure.split(":", 1)[0], host.in_scope) for failure in failures}
    return None in owners or bool(owners & set(host.reach(team, folder, rec["changed"], base=rec["base"])))
