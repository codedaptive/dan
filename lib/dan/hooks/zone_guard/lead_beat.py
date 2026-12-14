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

from dan.hooks.zone_guard.request_root import request_root

from dan.hooks.zone_guard.hotfix_notice import _candidates


def _request(ctx, d):
    # The call's own paths name the folder; the cwd is the fallback, since the harness resets a subagent's cwd to
    # the worktree it was started in, not its request folder.
    for path in [*_candidates({**d, "cwd": None}), d.get("cwd")]:
        root = isinstance(path, str) and path.startswith("/") and request_root(ctx,
            ctx.ports.files.realpath(path), str(ctx.TEAM_ROOT), ctx.LANE)
        if root:
            return root.name
    return None


def _since(ctx, record, now):
    try:
        since = json.loads(ctx.ports.files.read_text(record))["since"]
    except (OSError, ValueError, TypeError, KeyError):
        return now
    return since if type(since) in (int, float) else now


def lead_beat(ctx, d) -> None:
    """Create or refresh the lead record of the request folder this PreToolUse call works in (module docstring).
    Writes only with a team root and lane set and when land/wo already exists (land owns it); best effort: any
    failure is silent and blocks nothing.
    Hooks never delete the record."""
    if not ctx.TEAM_ROOT or not ctx.LANE:
        return
    try:
        name = _request(ctx, d)
        records = ctx.TEAM_ROOT / "land" / "wo"
        if not name or not ctx.isdir(records):
            return
        record, now = records / f"{name}.lead", ctx.ports.clock.now()
        body = {"session": d.get("session_id"), "pid": ctx.parent_pid, "since": _since(ctx, record, now), "beat": now}
        ctx.ports.files.write_atomic(record, json.dumps(body), mode=0o600)
    except Exception:
        # ValueError from realpath on a NUL byte included: the beat never fails or blocks the hook.
        return
