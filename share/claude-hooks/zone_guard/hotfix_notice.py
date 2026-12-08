import os

from request_root import request_root
from zone_guard.config import LANE, TEAM_ROOT

# Only a request lead is shown the notice: the spec (§22 step 5) addresses it to the lead of the request, and a lead
# gets no mail.
_LEAD_TYPE = "request-lead"
_PATH_KEYS = ("file_path", "path", "notebook_path", "projectPath")
_SHELL_PUNCTUATION = "'\"`;|&()<>"


def _candidates(d):
    # The harness resets a subagent's cwd between calls to the folder it was started in (for a request lead, the git
    # worktree the harness gave it, not its jj request folder), so the call's own paths are read too, to tell
    # that the call works in the request folder.
    found = [d.get("cwd")]
    tool_input = d.get("tool_input") or {}
    found += [tool_input.get(k) for k in _PATH_KEYS]
    command = tool_input.get("command")
    if isinstance(command, str):
        found += [w.strip(_SHELL_PUNCTUATION) for w in command.split()]
    return [p for p in found if isinstance(p, str) and p.startswith("/")]


def _take(name):
    # The notice read is <team root>/land/wo/<request>.hotfix-notice, not a file in the request folder.
    notice = TEAM_ROOT / "land" / "wo" / f"{name}.hotfix-notice"
    shown = TEAM_ROOT / "land" / "wo" / f"{name}.hotfix-notice.shown"
    if not notice.exists():
        return None
    # Renamed before it is read: a line appended after the rename makes a new notice, shown in turn. A failed
    # rename shows nothing (the notice stays for the next call); a failed read after the rename shows nothing
    # and the text stays in `.shown`. So the same text is never shown twice.
    try:
        os.replace(notice, shown)
        return shown.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def hotfix_notice(d) -> str | None:
    """Land's hotfix notice for a request lead's call in one of its lane's request folders (spec §22 step 5), shown
    once. The request is the folder's name under <team>/wo/<lane>/ (request_root), so the folder needs no .jj."""
    if not d.get("agent_id") or d.get("agent_type") != _LEAD_TYPE or not TEAM_ROOT or not LANE:
        return None
    try:
        roots = [request_root(os.path.realpath(p), str(TEAM_ROOT), LANE) for p in _candidates(d)]
    except ValueError:
        # realpath raises ValueError on a path holding a NUL byte, which a hook's JSON input can carry.
        return None
    names = dict.fromkeys(r.name for r in roots if r)
    texts = [t for t in map(_take, names) if t]
    return "\n\n".join(texts) or None
