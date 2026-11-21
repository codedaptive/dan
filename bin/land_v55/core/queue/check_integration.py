# check_integration: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def check_integration(team: Team, rec: dict, only_docs: bool, files: list[str] | None = None,
                      base: str | None = None) -> list[str]:
    """Stage 2 at land: check ruling numbers, compile, then run the repo's unit tests (only with CODETEAM_KINDS_BY_NAME
    off: on, units are the lead's record, D495). No integration test step runs here: queue-run runs it once for the
    batch of ready entries (rule 13, D554). Returns the zones the change reaches. files: what the check
    reaches from, default the record's own; a set passes its merged files without saving them in the first member's
    record (D382). base: the commit files were measured from, which lets reach read a changed Cargo.lock (D486)."""
    if dup := duplicate_rulings(rec["tree"]):
        die(f"FAIL numbered entry used twice: {', '.join(dup)} (R-21)", GATE)
    if only_docs:
        return []
    files = rec["files"] if files is None else files
    zones = reach(team, rec["tree"], files, base=base)
    if not stage2_steps(team, rec, compile_steps(team, rec["tree"], zones), "integration", concurrent=False,
                        kind="compile"):
        sys.exit(GATE)
    if not kinds_by_name(getattr(team, "m", {}).get("env", {})):
        steps = repo_test_steps(rec["tree"], team.c("unit_tests", "tests/unit"), "unit", "land", str(HERE / "zone-tool"))
        if steps and not stage2_steps(team, rec, steps, "unit"):
            sys.exit(GATE)
    return zones
