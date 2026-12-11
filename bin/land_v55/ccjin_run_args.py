from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def ccjin_run_args(team: Team, zone: str, level: str) -> list[str]:
    """ccjin's arguments for a zone named by ids (own_checks_scope None; SPEC-tatertot-stage5 §1, §2 G4), for G4
    (level zone): `run <id>...` with the lane's jin_checks.<level> ids, as zone-tool's ccjin_selector does, or for orc,
    which has no lane, the manifest's orchestrator_jin_checks.<level> ids (§1 "The orc zone"). With no ids it is `run`
    alone: the zone selects no check at the level, and ccjin_zit runs no ccjin on it, since ccjin would select every
    check."""
    checks = team.m.get("orchestrator_jin_checks", {}) if zone == "orc" else host.lane_rec(team, zone).get(
        "jin_checks", {})
    return ["run", *(checks.get(level) or [])]
