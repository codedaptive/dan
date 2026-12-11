# run_validation_tick: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def run_validation_tick(team: Team, tier: dict, C: str) -> tuple[dict | None, tuple | None]:
    # Before Stage 6 admission, so a commit that needs no run neither runs nor waits, here or on a reserved host
    # (due_validation lets it through) (SPEC v5.5 Stage 7 step 1, creator #7311).
    if (P := unchanged_since_pass(team, validation_rows(team), C)) is not None:
        row = skip_validation(team, C, P)
        promote_validated(team, C, row)
        return row, None
    with (stage_admit("Stage 6", f"validation at {C[:10]}") if tier.get("local") else nullcontext()):
        job = (time.time(), lambda: f"Stage 6 validation at {C[:10]}")
        row = validate_one(team, tier, C)
    # A promotion's docs stamp may need Stage 2 admission, so release Stage 6 first.
    promote_validated(team, C, row)
    return row, job
