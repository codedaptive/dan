from __future__ import annotations

host: object


def zone_check_ids(team: Team, tree: Path, zone: str, level: str) -> list[str]:
    """The ccjin check ids of zone at level (SPEC-tatertot-stage5 §2 G1, G4): the lane's jin_checks (orc's
    orchestrator_jin_checks) for a zone named by ids, else a folder zone's own checks in the jin.toml files at or
    under its path in tree (own_check_ids, which raises ValueError for a check file it cannot read)."""
    scope = host.own_checks_scope(team, zone)
    if scope is None:
        return host.ccjin_run_args(team, zone, level)[1:]
    return host.own_check_ids(host.Path(tree), *scope, level)
