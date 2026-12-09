# ccjin_validate: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def ccjin_validate(team: Team, a: dict, C: str) -> dict:
    """G9's validation of C on a ccjin team. A remote tier runs its own suite there, through check_at with disk_check
    as validate_one does for a team without ccjin, and keeps no receipts: ccjin's receipts are read off the clone's
    disk, so they come back only from a local tier, where what runs is ccjin, never the tier's suite
    (SPEC-tatertot-stage5 §2 G9). On a local tier, check_at runs land-check with the suite
    ":", which runs nothing: land-check checks the toolchain fingerprint, stopping with a toolchain result on a
    mismatch, then checks the clone out at C and cleans it; then ccjin_validation_runs makes the ccjin runs there,
    recorded under "ccjin". ccjin's exit 1 means a check ran and failed, so a level exiting 1 makes the result "fail";
    any other non-zero exit means ccjin gave no pass or fail verdict (no check failed), so it makes the result
    "broken", with a detail naming the level and its exit code, for validate_one to rerun rather than file. A status
    answer it cannot read before the runs makes the result "error" with that line, and nothing is held. Otherwise the
    run's receipts file set (the clone's validation/jin/ against C's tree) is held for the next G7 receipts commit
    (hold_receipts), under the landing lock taken around the hold only. When every level exited 0 or was not run,
    _ccjin_unproven reads each run level's `ccjin status` again (SPEC v5.5 §10 step 4, "A check left unproven"): a
    listed check whose verdict is not "proven" makes the result "unproven", with a detail naming the checks, for
    validate_one to rerun rather than file; an answer it cannot read makes the result "error" with that line. It reads
    status, not `ccjin proven <C>`: proven reads only C's committed receipts, and this run's receipts are held
    uncommitted in the clone, so proven would call every fresh run unproven. The result is "pass", "fail", "broken",
    "unproven", "error", or check_at's own result when land-check did not pass or fail."""
    if not a.get("local"):
        return check_at(team, a, C, "validation", disk_check)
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
    if 1 in runs.values():
        return res | {"ccjin": runs, "result": "fail"}
    if broke := [f"ccjin run --level {level} exited {code}" for level, code in runs.items()
                 if code not in (0, "no checks")]:
        return res | {"ccjin": runs, "result": "broken", "detail": "; ".join(broke)}
    unproven = _ccjin_unproven(team, a, ccjin, runs)
    if isinstance(unproven, str):
        return res | {"ccjin": runs, "result": "error", "detail": unproven}
    if unproven:
        return res | {"ccjin": runs, "result": "unproven",
                      "detail": "checks unproven after ccjin run: " + ", ".join(unproven)}
    return res | {"ccjin": runs}


def _ccjin_unproven(team: Team, a: dict, ccjin: str, runs: dict) -> list[str] | str:
    """The ids, in ccjin's order, of the checks G9's ccjin runs left unproven (SPEC v5.5 §10 step 4, "A check left
    unproven"): for each level in runs that was run (not "no checks"), `ccjin status --level <level> --json` in tier
    a's clone with the same per-level env as ccjin_validation_runs, and every listed check whose "verdict" is not
    "proven". status, not `ccjin proven <C>`: proven reads only C's committed receipts, and G9's fresh receipts are
    still uncommitted in the clone (held for the next G7 receipts commit), so proven would call every fresh run
    unproven; status reads the code as it stands in the clone, receipts included. A str, one line naming the answer,
    when an answer is not a JSON object with a "checks" list and no "error" key."""
    ids = []
    for level in (level for level, code in runs.items() if code != "no checks"):
        words = ["status", "--level", level, "--json"]
        status = subprocess.run([ccjin, *words], cwd=a["path"],
                                env=dict(team_env(team, level), **a.get("remote_env", {})),
                                capture_output=True, text=True)
        try:
            answer = json.loads(status.stdout)
        except ValueError:
            answer = None
        if not (isinstance(answer, dict) and "error" not in answer and isinstance(answer.get("checks"), list)):
            return (f"ccjin {' '.join(words)} answered (exit {status.returncode}): "
                    f"{(status.stdout.strip() or status.stderr.strip())[:300]}")
        ids += [check["id"] for check in answer["checks"] if check.get("verdict") != "proven"]
    return ids
