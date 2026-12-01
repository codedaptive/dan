# ccjin_validate: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def ccjin_validate(team: Team, a: dict, C: str) -> dict:
    """G9's validation of C on a ccjin team (SPEC-tatertot-stage5 §2 G9), in place of check_at's alone: what runs is
    ccjin, never the tier's suite. A remote tier gives an error result and runs nothing: the receipts are read off the
    clone's disk, so they come back only from a local tier. On a local tier, check_at runs land-check with the suite
    ":", which runs nothing: land-check checks the toolchain fingerprint, stopping with a toolchain result on a
    mismatch, then checks the clone out at C and cleans it; then ccjin_validation_runs makes the ccjin runs there,
    recorded under "ccjin", and any run that exits other than 0 makes the result "fail". A status or proven answer it
    cannot read makes the result "error" with that line, and nothing is held. Otherwise the run's receipts file
    set (the clone's validation/jin/ against C's tree) is held for the next G7 receipts commit (hold_receipts), under
    the landing lock taken around the hold only."""
    if not a.get("local"):
        return {"hash": C, "result": "error", "time": now(),
                "detail": "ccjin receipts come back only from a local tier ([land.validate]); validation not run"}
    res = check_at(team, a, C, "validation", suite=":")
    if res["result"] not in ("pass", "fail"):
        return res
    ccjin, places = find_tool("ccjin")
    if ccjin is None:
        return res | {"result": "error", "detail": f"ccjin is not on {places[0]} nor in {places[1]}"}
    clone = Path(a["path"])
    before = tree_receipts(clone, C)
    runs = ccjin_validation_runs(team, a, C, ccjin)
    if isinstance(runs, str):
        return res | {"result": "error", "detail": runs}
    if file_set := receipts_file_set(before, receipt_files(clone)):
        with Lock(team):
            hold_receipts(team, file_set)
    failed = any(code not in (0, "no checks", None) for code in (runs["validation"], runs["rerun_exit"]))
    return res | {"ccjin": runs} | ({"result": "fail"} if failed else {})
