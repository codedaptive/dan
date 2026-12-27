"""Step outcomes and the explanation sent back for failed integration."""
from dan.failures.frames_text import frames_text


def step_failed(outcome: str) -> bool:
    return outcome not in ("PASS", "SKIPPED")


def callees_incomplete_clause(result: dict) -> str:
    """"" when the step result names no test with incomplete callees; else the clause naming them."""
    if not result.get("callees_incomplete"):
        return ""
    return (f"CodeGraph's callees were incomplete for {', '.join(result['callees_incomplete'])}; "
            "matched on the stack alone")


def _failed(results: list[dict]) -> list[str]:
    """One line per failed step (a SKIPPED one gets none): its name and outcome, failing tests, log path or last
    lines, and which failing tests were matched on their stack alone because CodeGraph's callees were incomplete."""
    failed = []
    for result in results:
        if not step_failed(result["outcome"]):
            continue
        line = f"{result['name']} ({result['outcome'].lower()})"
        if result.get("failing"):
            line += f": failing tests {', '.join(result['failing'])}"
        if result.get("log"):
            line += f"; log {result['log']}"
        elif result.get("tail"):
            line += f"; last lines: {' | '.join(result['tail'])}"
        if clause := callees_incomplete_clause(result):
            line += f"; {clause}"
        failed.append(line)
    return failed


def integration_send_back(wos: list[str], integration: str, M: str, results: list[dict], frames: list[list]) -> str:
    """The message for work orders wos, tested at commit M on the tip of branch integration (the branch every work
    order tree is cut from, so the failure is the batch's own); results are the step results of that run (a failed
    step may carry "failing" test names, "log", "tail" and "callees_incomplete"); frames are the
    [path, line] frames of the failure that the work orders' diff holds (line None: the file only)."""
    matched = f" Its diff holds code on the failure's path: {frames_text(frames)}." if frames else ""
    return (f"{', '.join(wos)} did not land: the combined integration tests failed at queue-run, tested on "
            f"{integration}'s tip with the queue's other ready work orders, at {M[:10]}.{matched} Failed: "
            f"{'; '.join(_failed(results))}. Nothing of it landed and it is out of the queue; its tree is kept. Fix it "
            "in the same work order tree and run land again.")
