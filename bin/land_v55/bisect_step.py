from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def bisect_step(team: Team, a: dict, P: str, C: str, c: str, target: set[str],
                confirm: bool = False) -> tuple[bool | None, str | None]:
    """One probe at c for the bisect of P..C (bisect_probe: a run, and its rerun when it did not finish), printed and
    logged to BISECT_FILE with the last run's result, never to the validation results; its test names come from
    validation_test_rows and its failures are sorted for load, as C's are. c is bad when it fails or hangs with every
    target name, good when it passes or, in the search, fails or hangs with none of them and names its failures (a
    bare "suite" failure, or one naming nothing, hides what broke, so it is not evidence the squash is clean). A
    confirm run is good only when it passes.
    Returns whether c is bad, and why it stops the search (None: decided); (None, None) when the probe's last run did
    not finish (broken or unproven), so the bisect stops with no answer."""
    res, names = host.bisect_probe(team, a, c)
    print(f"bisect {P[:10]}..{C[:10]}: {c[:10]} {res['result']}")
    with (team.dir / host.BISECT_FILE).open("a") as log:
        log.write(host.json.dumps({"time": host.now(), "failed": C, "from": P, "commit": c, "result": res["result"],
                              "failing": sorted(names)}) + "\n")
    if res["result"] in host.UNFINISHED:
        return None, None
    failed = res["result"] in ("fail", "hung")
    if failed and target <= names:
        return True, None
    if res["result"] == "pass" or (failed and not confirm and names and not target & names and "suite" not in names):
        return False, None
    if failed:
        return False, f"{c[:10]} fails differently: {', '.join(sorted(names)) or 'nothing named'}"
    return False, f"{c[:10]} could not be validated: {res['result']}"
