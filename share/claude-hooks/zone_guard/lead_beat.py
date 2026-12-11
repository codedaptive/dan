"""lead_beat: the heartbeat of the lead working in a request folder, for land's live-lead check.

Land's finish_ended_folders judges a request folder ended when it has been idle past idle_hours by
git_last_activity. A live lead's folder can be idle by that test, so this record is for telling a live
lead's folder from an idle one: `<team root>/land/wo/<request>.lead`, JSON
{"session", "pid", "since", "beat"} (epoch seconds; pid is the Claude process that ran the hook, informational only).
The name does not end in .json because land reads every wo/*.json as a request record.

Known limit: the pretool hook's PreToolUse matcher (zone-guard.py) is Edit|Write|MultiEdit|NotebookEdit|Bash, so a
stretch of Read or Grep calls alone does not beat. Widening the matcher is a settings change, creator's.
"""
import json
import os
import tempfile
import time

from request_root import request_root
from zone_guard.config import LANE, TEAM_ROOT
from zone_guard.hotfix_notice import _candidates


def _request(d):
    # The call's own paths name the folder; the cwd is the fallback, since the harness resets a subagent's cwd to
    # the worktree it was started in, not its request folder.
    for path in [*_candidates({**d, "cwd": None}), d.get("cwd")]:
        root = isinstance(path, str) and path.startswith("/") and request_root(
            os.path.realpath(path), str(TEAM_ROOT), LANE)
        if root:
            return root.name
    return None


def _since(record, now):
    try:
        since = json.loads(record.read_text(encoding="utf-8"))["since"]
    except (OSError, ValueError, TypeError, KeyError):
        return now
    return since if type(since) in (int, float) else now


def lead_beat(d) -> None:
    """Create or refresh the lead record of the request folder this PreToolUse call works in (module docstring).
    Writes only with a team root and lane set and when land/wo already exists (land owns it); best effort: any
    failure is silent and blocks nothing.
    Hooks never delete the record."""
    if not TEAM_ROOT or not LANE:
        return
    try:
        name = _request(d)
        records = TEAM_ROOT / "land" / "wo"
        if not name or not records.is_dir():
            return
        record, now = records / f"{name}.lead", time.time()
        body = {"session": d.get("session_id"), "pid": os.getppid(), "since": _since(record, now), "beat": now}
        fd, temp = tempfile.mkstemp(prefix=f".{name}.lead.", dir=records)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(body, f)
            os.replace(temp, record)
        finally:
            if os.path.exists(temp):
                os.unlink(temp)
    except Exception:
        # ValueError from realpath on a NUL byte included: the beat never fails or blocks the hook.
        return
