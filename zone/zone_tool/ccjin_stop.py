"""The rc for a ccjin answer that gives no checks to run (ccjin_stop)."""
from zone_tool.ccjin_exit import NO_VERDICT


def ccjin_stop(answer: dict) -> int | None:
    """NO_VERDICT for an answer that gives no checks to run, after printing why: ccjin's error answer (a missing
    tool, a broken seam, a usage error, output that is not JSON, paths not checked out; its line ends with the first
    of the answer's reason, what, tool, paths (comma-joined) and path it has), problems in a check file, or no checks
    list; else None."""
    if "error" in answer:
        detail = (answer.get("reason") or answer.get("what") or answer.get("tool")
                  or ", ".join(answer.get("paths", [])) or answer.get("path") or "")
        print(f"ccjin {answer.get('verb', '')}: {answer['error']}" + (f": {detail}" if detail else ""), flush=True)
        return NO_VERDICT
    if problems := answer.get("problems"):
        for p in problems:
            print(f"{p['file']}:{p['line']}:{p['col']}: {p['what']} ({p['fix']})" if isinstance(p, dict) else p,
                  flush=True)
        return NO_VERDICT
    if "checks" not in answer:
        print(f"ccjin {answer.get('verb', '')}: the answer has no checks list", flush=True)
        return NO_VERDICT
    return None
