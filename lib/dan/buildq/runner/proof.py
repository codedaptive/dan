"""A build queue job keeps result IDs from the final batch, never a zone record."""
import errno
import json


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
    rows = report.get("tests")
    counts = [report.get(key) for key in ("answered", "ran")]
    if (not isinstance(rows, list) or any(type(n) is not int or n < 0 for n in counts)
            or len(rows) != sum(counts) or type(report.get("exit", code)) is not int or report.get("exit", code) != code):
        return None
    if any(not isinstance(row, dict) or not isinstance(row.get("result_id"), str) for row in rows):
        return None
    return [row["result_id"] for row in rows]


def _reason(code, report, tree):
    if code in (0, 1):
        return (f"cjin prove exited {code} with no readable report: no --json line whose "
                "tests each carry a result_id.")
    if code in (3, 4):
        refusal = report.get("refusal")
        if isinstance(refusal, str) and refusal:
            return refusal
        if isinstance(refusal, dict):
            message, files = refusal.get("message"), refusal.get("files")
            if isinstance(message, str) and message:
                if isinstance(files, list) and files and all(isinstance(p, str) for p in files):
                    return f"{message} (files: {', '.join(files)})"
                return message
        return "cjin prove refused the run." if code == 3 else "cjin prove reported an error."
    if code == 5:
        return (f"Work remains in {tree}. Run cjin prove there until it no longer exits 5, "
                "then submit again.")
    return f"cjin prove gave no exit of its own (exit {code})."


def proof_fields(files, log, job, code):
    report = _last_object(files, log, job.get("log_offset") or 0) if code in (0, 1, 3, 4) else {}
    if code in (0, 1) and (ids := _ids(report, code)) is not None:
        return dict(state="done", result=("PASS", "FAIL")[code], result_ids=ids)
    return dict(state="broken", reason=_reason(code, report, job.get("worktree")))
