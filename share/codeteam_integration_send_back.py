"""The REQUEST that sends a work order back from queue-run's integration step (rule 13, Bob 2026-11-17; D554).

A queued entry that fails Stage 2's integration step alone (the batch bisected down to it) goes back to its zone's
coordinator with the failing steps, their failing tests and their log paths, as rule 13 asks ("sent back to the zone
that owns the failing code, by file and line").
"""


def integration_send_back(wos: list[str], integration: str, M: str, results: list[dict]) -> str:
    """The message for work orders wos, tested at commit M on the tip of branch integration (the branch every work
    order tree is cut from, so the failure is the work order's own); results are the step results of that run
    (a step that did not pass may carry "failing" test names, "log" and "tail")."""
    failed = []
    for result in results:
        if result["outcome"] == "PASS":
            continue
        line = f"{result['name']} ({result['outcome'].lower()})"
        if result.get("failing"):
            line += f": failing tests {', '.join(result['failing'])}"
        if result.get("log"):
            line += f"; log {result['log']}"
        elif result.get("tail"):
            line += f"; last lines: {' | '.join(result['tail'])}"
        failed.append(line)
    return (f"{', '.join(wos)} did not land: Stage 2's integration step failed at queue-run, tested on {integration}'s "
            f"tip with the queue's other ready work orders and then alone, at {M[:10]}. Failed: {'; '.join(failed)}. "
            "Nothing of it landed and it is out of the queue; its tree is kept. Fix it in the same work order tree "
            "and run land again.")
