"""A build queue job keeps result IDs from the final batch, never a zone record."""
import errno
import json

from dan.jin.proof import read_proof
from dan.model.errors import JinError


def log_offset(files, log):
    try:
        return files.info(log).size
    except OSError as error:
        if error.errno != errno.ENOENT:
            raise
        return 0


def _last_object(files, log, offset):
    try:
        output = files.read_bytes(log, offset=offset)
    except OSError:
        return {}
    # stderr shares the log and may follow the JSON line.
    for line in reversed(output.splitlines()):
        try:
            obj = json.loads(line)
        except (ValueError, RecursionError):
            continue
        if isinstance(obj, dict):
            return obj
    return {}


def _proof(report, code):
    try:
        proof = read_proof(report)
    except JinError:
        return None
    return proof if proof["exit"] == code else None


def _proved_nothing(proof):
    tests = proof["tests"]
    return not proof["answered"] and bool(tests) and all(row["outcome"] == "skipped" for row in tests)


def _refusal(report):
    refusal = report.get("refusal")
    if isinstance(refusal, str) and refusal:
        return refusal
    if isinstance(refusal, dict):
        message, files = refusal.get("message"), refusal.get("files")
        if isinstance(message, str) and message:
            if isinstance(files, list) and files and all(isinstance(p, str) for p in files):
                return f"{message} (files: {', '.join(files)})"
            return message
    return None


def _reason(code, report, job):
    if code in (0, 1):
        return (f"ccjin prove exited {code} with no readable report: no --json line whose "
                "tests each carry a result_id.")
    if code in (3, 4):
        return _refusal(report) or ("ccjin prove refused the run." if code == 3 else "ccjin prove reported an error.")
    if code == 5:
        tries = (job.get("repeats") or 0) + 1
        return f"Jin could not answer: {_refusal(report) or f'ccjin prove still exited 5 after {tries} tries.'}"
    if code == "unknown" and type(report.get("exit")) is int:
        return _adopted_reason(report)
    return f"ccjin prove gave no exit of its own (exit {code})."


def _adopted_reason(report):
    parts = [f"Jin's report gave exit {report['exit']}"]
    if refusal := _refusal(report):
        parts.append(f"refusal: {refusal}")
    remaining = report.get("remaining")
    if type(remaining) is int and remaining > 0:
        parts.append(f"{remaining} tests remaining")
    return "; ".join(parts) + "."


def proof_fields(files, log, job, code):
    report = _last_object(files, log, job.get("log_offset") or 0) if code in (0, 1, 3, 4, 5, "unknown") else {}
    if code in (0, 1) and (proof := _proof(report, code)) is not None:
        if code == 0 and _proved_nothing(proof):
            return dict(state="broken", result="SKIPPED", reason=(
                f"ccjin prove proved nothing: all {len(proof['tests'])} tests it ran were skipped."))
        ids = [row["result_id"] for row in proof["tests"]
               if row["result_id"] is not None and row["outcome"] != "skipped"]
        return dict(state="done", result=("PASS", "FAIL")[code], result_ids=ids)
    return dict(state="broken", reason=_reason(code, report, job))
