# due_validation: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def due_validation(team: Team) -> tuple[dict, str] | None:
    """The tier and commit to validate now, or None. The v5.4 move (runner_unmoved, move_tip) does not hold a
    [land] v55 team, whose target is the base's tip."""
    if halted(team) or (not team.v55 and runner_unmoved(team, "validate-run")):
        return None
    C = stage6_target(team)
    tier = alpha_cfg(team)
    rows = stage_rows(team, validation_rows(team), None if team.v55 else move_tip(team))
    if tier and validate_due(rows, C, time.time(), float(team.c("validate_retry_min", 60)) * 60):
        # A reserved host holds only a run that is needed: run_validation_tick skips one that is not (SPEC v5.5
        # Stage 7 step 1, creator #7311), and a skip never touches the host.
        if (not tier.get("local") and tier.get("host") and unchanged_since_pass(team, validation_rows(team), C) is None
                and host_reserved(tier["host"], C)):
            return None
        return tier, C
    return None
