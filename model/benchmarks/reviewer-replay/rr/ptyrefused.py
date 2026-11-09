"""Mark output matching a pseudo-terminal open failure for exclusion from scoring or warm restore.

In a live run only tool output is evidence: assistant text and final answers may merely discuss a refusal.
In a model-free warm pre-run the whole process log is evidence. A nearby pty.py
frame or openpty source line anchors the exception. Layer 9's reused terminal number (K-22) is a known cause;
a machine genuinely out of ptys prints the same sign. The recorded-traceback gap remains: a run that prints a
recorded traceback in tool output is marked too. The mark excludes scoring and asks for a fresh run, never a pass.
"""
from __future__ import annotations

import json
import re

from .timecap import CapResult

PTY_REFUSED = "pty-refused"
PTY_UNCHECKED = "pty-unchecked"
EXIT_PTY_REFUSED = 6

_PTY_FRAME = re.compile(r'File "(?:[^"\n]*/)?pty\.py", line \d+, in (?:_open_terminal|openpty)')


def find_in_text(text: str) -> list[str]:
    """Return exception lines with their nearest pty-open anchor in the preceding six lines."""
    lines = text.splitlines()
    evidence = []
    for i, line in enumerate(lines):
        exception = line.strip()
        if exception == "OSError: out of pty devices":
            qualifies = _PTY_FRAME.fullmatch
        elif exception.startswith("PermissionError: [Errno 1] Operation not permitted"):
            qualifies = lambda source: "openpty(" in source
        else:
            continue
        for source in reversed(lines[max(0, i - 6):i]):
            if qualifies(source.strip()):
                evidence.append(f"{exception} ({source.strip()})")
                break
    return evidence


def _tool_text(content: object) -> str:
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    return "\n".join(block["text"] for block in content
                     if isinstance(block, dict) and block.get("type") == "text"
                     and isinstance(block.get("text"), str))


def _tool_outputs(event: object) -> list[str]:
    if not isinstance(event, dict) or event.get("type") != "user":
        return []
    message = event.get("message")
    if not isinstance(message, dict) or not isinstance(message.get("content"), list):
        return []
    return [_tool_text(block.get("content")) for block in message["content"]
            if isinstance(block, dict) and block.get("type") == "tool_result"]


def find_in_stream(data: bytes) -> list[str]:
    """Read only user events' tool_result text, keeping the first five distinct evidence strings."""
    evidence = []
    for line in data.splitlines():
        try:
            event = json.loads(line.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        for text in _tool_outputs(event):
            for hit in find_in_text(text):
                if hit not in evidence:
                    evidence.append(hit)
                    if len(evidence) == 5:
                        return evidence
    return evidence


def find_in_log(data: bytes) -> list[str]:
    """Read raw process output as UTF-8 with replacement, keeping the first five distinct evidence strings."""
    return list(dict.fromkeys(find_in_text(data.decode("utf-8", errors="replace"))))[:5]


def outcome(cap_status: str, evidence: list[str]) -> str:
    """Evidence marks the run pty-refused regardless of how its capped process ended."""
    return PTY_REFUSED if evidence else cap_status


def result_record(res: CapResult, stream: bytes | None, *, fingerprint: str, case: str,
                  effort_label: str) -> dict:
    """Build the live result; an unreadable stream fails closed rather than permitting a score."""
    evidence = find_in_stream(stream) if stream is not None else None
    return {
        "status": PTY_UNCHECKED if evidence is None else outcome(res.status, evidence),
        "cap_status": res.status,
        "returncode": res.returncode,
        "elapsed_s": res.elapsed_s,
        "fingerprint": fingerprint,
        "case": case,
        "effort_label": effort_label,
        "pty_refused": evidence,
    }
