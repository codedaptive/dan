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


def _ids(report, code):
    try:
        proof = read_proof(report)
    except JinError:
        return None
    if proof["exit"] != code:
        return None
    return [row["result_id"] for row in proof["tests"] if row["result_id"] is not None]


def _refusal_text(refusal):
    if not isinstance(refusal, dict):
        return refusal if isinstance(refusal, str) else None
    message = refusal.get("message")
    if not isinstance(message, str) or not message:
        return None
    files = refusal.get("files")
    if isinstance(files, list) and files and all(isinstance(path, str) for path in files):
        return f"{message} (files: {', '.join(files)})"
    return message


def _reason(code, report, tree):
    if code in (0, 1):
        return (f"ccjin prove exited {code} with no readable report: no --json line whose "
                "tests each carry a result_id.")
    if code in (3, 4):
        if refusal := _refusal_text(report.get("refusal")):
            return refusal
        return "ccjin prove refused the run." if code == 3 else "ccjin prove reported an error."
    if code == 5:
        return (f"Work remains in {tree}. Run ccjin prove --level <level> there until it no longer exits 5, "
                "then submit again.")
    return f"ccjin prove gave no exit of its own (exit {code})."


def proof_fields(files, log, job, code):
    report = _last_object(files, log, job.get("log_offset") or 0) if code in (0, 1, 3, 4) else {}
    if code in (0, 1) and (ids := _ids(report, code)) is not None:
        return dict(state="done", result=("PASS", "FAIL")[code], result_ids=ids)
    return dict(state="broken", reason=_reason(code, report, job.get("worktree")))
