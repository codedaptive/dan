"""Map pre-J7 receipt data onto the proof contract."""
from dan.model.jin import Proof, TestResult


def receipt_proof(answer, *, running):
    """Legacy 5 is a broken check, never 'repeat'. Exit 6 is unproven, never a test failure."""
    code = answer["exit"]
    if code in (2, 3) or answer.get("error"):
        exit_code = 4 if not running or code == 3 else 3
    elif code == 0:
        exit_code = 0
    else:
        exit_code = 1
    tests = []
    for row in answer.get("checks", []):
        outcome = {"proven": "pass", "failed": "fail", "unproven": "unproven"}.get(row["verdict"], "error")
        tests.append(TestResult(
            test=row["id"], result_id=None if outcome == "unproven" else row.get("receipt"), outcome=outcome,
            seconds=row.get("ran_seconds"), disputed=bool(row.get("disputed")),
            answered=bool(row.get("answered") if running else outcome != "unproven"),
        ))
    answered = sum(row["answered"] for row in tests)
    reason = answer.get("reason") or answer.get("error") or answer.get("next") or f"ccjin exited {code}"
    return Proof(exit=exit_code, tests=tests, inventory=len(tests), answered=answered,
                 ran=len(tests) - answered if running else 0, remaining=0,
                 refusal=reason if exit_code in (3, 4) else None, findings=answer.get("problems", []), feedback=[])


class ReceiptSelection:
    """Both receipt clients refuse an implicit selection before running a command."""

    def prove(self, root, *, base=None, env=None) -> Proof:
        reason = "ccjin 1.x requires explicit check or path selectors"
        if base is not None:
            reason += f" and cannot select from base {base}"
        return receipt_proof({"exit": 2, "error": reason}, running=True)
