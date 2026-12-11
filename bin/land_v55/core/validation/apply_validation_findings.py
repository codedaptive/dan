# apply_validation_findings: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def apply_validation_findings(team: Team, C: str, tests: list[dict], when: str, blame: dict | None = None) -> None:
    """Open, extend and close validation findings from C's tests; blame routes the new ones (bisect_blame)."""
    with FindingsLock(team):
        changes = recheck_findings(tests, [fix for fix in all_findings(team)
                                          if fix["state"] == "open" and fix.get("by") == "validation"])
        for name in changes["open"]:
            open_validation_finding(team, C, next(test for test in tests if test["name"] == name), when, blame)
        for fid in changes["add"]:
            feature = fid.rsplit("#", 1)[0]
            items = load_findings(team, feature)
            commits = next(item for item in items if item["id"] == fid)["commits"]
            if C not in commits:
                commits.append(C)
                save_findings(team, feature, items)
    # update_finding acquires its own lock. Record C so Stage 7 can recognize
    # that this passing run closes the finding on C itself.
    for fid in changes["close"]:
        update_finding(team, fid, state="closed", closed=when, fixed_by=None, closed_at=C,
                       reason=f"passes in validation at C {C[:10]}")
