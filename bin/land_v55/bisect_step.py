from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def bisect_step(team: Team, a: dict, P: str, C: str, c: str, target: set[str],
                confirm: bool = False) -> tuple[bool, str | None]:
    """One validation run at c for the bisect of P..C, printed and logged to BISECT_FILE, never to the validation
    results; its test names come from validation_test_rows, as C's do. c is bad when it fails or hangs with every
    target name, good when it passes or, in the search, fails or hangs with none of them and names its failures (a
    bare "suite" failure, or one naming nothing, hides what broke, so it is not evidence the squash is clean). A confirm run is good only when
    it passes. Returns whether c is bad, and why it stops the search (None: decided)."""
    res = host.check_at(team, a, c, "validation", host.disk_check if not a.get("local") else None)
    names = host.failing_names(host.validation_test_rows(team, a, c, res))
    print(f"bisect {P[:10]}..{C[:10]}: {c[:10]} {res['result']}")
    with (team.dir / host.BISECT_FILE).open("a") as log:
        log.write(host.json.dumps({"time": host.now(), "failed": C, "from": P, "commit": c, "result": res["result"],
                              "failing": sorted(names)}) + "\n")
    failed = res["result"] in ("fail", "hung")
    if failed and target <= names:
        return True, None
    if res["result"] == "pass" or (failed and not confirm and names and not target & names and "suite" not in names):
        return False, None
    if failed:
        return False, f"{c[:10]} fails differently: {', '.join(sorted(names)) or 'nothing named'}"
    return False, f"{c[:10]} could not be validated: {res['result']}"
