import json

BASE_FAILED_NEXT = "see the engine output above; --added-lines checks the change without running the base"


def base_did_not_build(stdout: str) -> bool:
    """Whether cctao's --json report is exit 5 with the next step it gives only when a rule failed on the base."""
    try:
        report = json.loads(stdout)
    except (ValueError, RecursionError):
        return False
    return isinstance(report, dict) and report.get("exit") == 5 and report.get("next") == BASE_FAILED_NEXT
