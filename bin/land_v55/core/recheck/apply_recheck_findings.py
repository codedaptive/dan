# apply_recheck_findings: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def apply_recheck_findings(team: Team, row: dict, owner: Callable[[dict], tuple[dict, dict]], tests: list[dict],
                           when: str) -> None:
    """Open, add to and close test findings from one recheck's tests at row["M"]. owner(test) gives the row and the
    landed record a new finding for that failing test is opened against (recheck_owner)."""
    # The lookup and creation share the findings lock so another writer cannot allocate the same id.
    with FindingsLock(team):
        changes = recheck_findings(tests, open_test_findings(all_findings(team)))
        for name in changes["open"]:
            test = next(test for test in tests if test["name"] == name)
            open_recheck_finding(team, *owner(test), test, when)
        for fid in changes["add"]:
            feature = fid.rsplit("#", 1)[0]
            items = load_findings(team, feature)
            if add_recheck_commit(items, fid, row["M"]):
                save_findings(team, feature, items)
    # update_finding takes its own lock; do not nest it under FindingsLock.
    # Keep the closing M so Stage 7 can check whether a candidate includes the passing recheck.
    for fid in changes["close"]:
        update_finding(team, fid, state="closed", closed=when, fixed_by=None, closed_at=row["M"],
                       reason=f"passes at M {row['M'][:10]}")
