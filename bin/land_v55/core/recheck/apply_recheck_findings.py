# apply_recheck_findings: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

# cmd_tool_check prints this, then the reason, as the last line of a check its tool could not run.
_COULD_NOT_RUN = "the check could not run:"
# The name of the one test a batch of refused steps counts as is this prefix, the cause, then ")".
_BATCH = "compile batch ("


def apply_recheck_findings(team: Team, row: dict, owner: Callable[[dict], tuple[dict, dict]], tests: list[dict],
                           when: str) -> None:
    """Open, add to and close test findings from one recheck's tests at row["M"]. owner(test) gives the row and the
    landed record a new finding for that failing test is opened against (recheck_owner).

    Batch rule: when every non-passing step's tail holds the same "the check could not run: <why>" refusal, the
    steps failed for one cause outside their zones (a missing tool, say), not for their code. They are counted as one
    failing test, "compile batch (<cause>)", opened against the first failing step's owner but with zone orc, so one
    REQUEST goes to the orchestrator instead of one finding per step per zone. Passing steps still close theirs.
    An open compile batch finding counts as passing in every recheck that is not refused for its cause (all steps
    pass, real failures, or another cause), so it closes there; its synthetic test exists only while steps refuse."""
    tests, owner = _batch_refusals(tests, owner)
    # The lookup and creation share the findings lock so another writer cannot allocate the same id.
    with FindingsLock(team):
        open_fixes = open_test_findings(all_findings(team))
        changes = recheck_findings(tests + _batches_passing(open_fixes, tests), open_fixes)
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


def _refusal_cause(test: dict) -> str | None:
    """The text from the could-not-run marker to the end of the last tail line holding it, stripped; None if none."""
    for line in reversed(test.get("tail") or []):
        if _COULD_NOT_RUN in line:
            return line[line.index(_COULD_NOT_RUN):].strip()
    return None


def _batches_passing(open_fixes: list[dict], tests: list[dict]) -> list[dict]:
    """A passing row for each open compile batch finding's test other than this recheck's own batch test."""
    own = {test["name"] for test in tests if "cause" in test}
    return [{"name": fix["test"], "result": "pass"} for fix in open_fixes
            if (fix["test"] or "").startswith(_BATCH) and fix["test"] not in own]


def _batch_refusals(tests: list[dict], owner: Callable[[dict], tuple[dict, dict]]
                    ) -> tuple[list[dict], Callable[[dict], tuple[dict, dict]]]:
    """The passing tests plus one compile batch test, and an owner routing it to orc, when every failing test shares
    one refusal cause; otherwise tests and owner unchanged. The batch test carries its "cause", which marks it as the
    batch test and tells open_recheck_finding no code is at fault."""
    failing = [test for test in tests if test["result"] != "pass"]
    causes = {_refusal_cause(test) for test in failing}
    if not failing or None in causes or len(causes) != 1:
        return tests, owner
    first = failing[0]
    cause = causes.pop()
    batch = {"name": f"{_BATCH}{cause})", "result": "fail", "cause": cause}
    if "log" in first:
        batch["log"] = first["log"]

    def orc_owner(_test: dict) -> tuple[dict, dict]:
        found_row, rec = owner(first)
        return found_row, dict(rec, zone="orc")
    return [test for test in tests if test["result"] == "pass"] + [batch], orc_owner
