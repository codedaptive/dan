from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def bisect_base(team: Team, a: dict, P: str, C: str, target: set[str]) -> set[str] | None:
    """The target names that fail at the bisect's base P too. P's newest validation row answers with none when it is a
    run that passed with every test "pass"; a skip row or a "load" test proves nothing about the target, so P is then
    run once (bisect_probe), printed and logged to BISECT_FILE as a base run. A run that fails or hangs answers the
    target names it fails with; one that passes, or could not run (error, toolchain), answers none. None: the run did
    not finish (broken or unproven, after its rerun)."""
    row = next((row for row in reversed(host.validation_rows(team)) if row["commit"] == P), None)
    if row and row["result"] == "pass" and not row.get("skipped") and all(
            test["result"] == "pass" for test in row["tests"]):
        return set()
    res, names = host.bisect_probe(team, a, P)
    print(f"bisect {P[:10]}..{C[:10]}: base {P[:10]} {res['result']}")
    with (team.dir / host.BISECT_FILE).open("a") as log:
        log.write(host.json.dumps({"time": host.now(), "failed": C, "from": P, "commit": P, "result": res["result"],
                                   "failing": sorted(names), "base": True}) + "\n")
    if res["result"] in host.UNFINISHED:
        return None
    return target & names if res["result"] in ("fail", "hung") else set()
