import json
import os
import shlex
import sys

from provenance_hook.add_trailers import add_trailers
from provenance_hook.commit_dir import commit_dir
from provenance_hook.git import git
from provenance_hook.gitdir_of import gitdir_of
from provenance_hook.is_commit import is_commit
from provenance_hook.load import load
from provenance_hook.who import who

_EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
# A Backporter's commits are public release commits and carry plain messages, so they get no trailers. Both launchers
# set CODETEAM_SESSION to the assistant's manifest name (v1 write_launch_script in
# bin/land_v55/session/launch/write_launch_script.py; v2 write_launch_script in
# v2/codeteam2/team/team_write_launch_script.py, bound as Team.write_launch_script in v2/codeteam2/team/team.py),
# which is "Backporter" in moot, mortar and temperare (Orc-Codeteam-jj #6183).
_BACKPORTER = "Backporter"


def main():
    d = json.load(sys.stdin)
    if os.environ.get("CODETEAM_PROVENANCE_DEBUG"):
        open(os.path.expanduser(os.environ["CODETEAM_PROVENANCE_DEBUG"]), "a").write(json.dumps({k: v for k, v in d.items() if k not in ("tool_input", "tool_response")}) + "\n")
    ev, tool = d.get("hook_event_name"), d.get("tool_name")
    inp = d.get("tool_input") or {}; cwd = d.get("cwd") or os.getcwd()
    agent = d.get("agent_type") or ""
    if ev == "PostToolUse" and tool in _EDIT_TOOLS:
        f = inp.get("file_path") or inp.get("notebook_path")
        if not f: return 0
        f = os.path.realpath(f if os.path.isabs(f) else os.path.join(cwd, f))
        gd, top = gitdir_of(f)
        if not gd: return 0
        rec = {"f": os.path.relpath(f, top), **who(d, agent, top)}
        with open(os.path.join(gd, "codeteam-provenance.jsonl"), "a") as fh:
            fh.write(json.dumps(rec) + "\n")
        return 0
    if tool != "Bash" or not is_commit(inp.get("command", "")):
        return 0
    if ev == "PreToolUse" and os.environ.get("CODETEAM_SESSION") == _BACKPORTER:
        return 0
    cmd = inp["command"]; wd = commit_dir(cmd, cwd); gd, top = gitdir_of(wd)
    if not gd: return 0
    p, recs = load(gd)
    if ev == "PreToolUse":
        groups = []
        if not recs:  # edited by Bash (sed, scripts) or nothing recorded: the committer is the writer
            recs = [who(d, agent, top)]
        for r in recs:
            g = (r["agent"], r.get("model", ""), r.get("effort", ""))
            if g not in groups: groups.append(g)
        tr = []
        for a, m, e in groups:
            tr += ["--trailer", f"Agent: {a}", "--trailer", f"Model: {m or 'unknown'}", "--trailer", f"Effort: {e or 'unknown'}"]
        br = git(wd, "rev-parse", "--abbrev-ref", "HEAD")
        if br: tr += ["--trailer", f"Worktree: {br}"]
        # the model may not write its own provenance
        new = add_trailers(cmd, " " + " ".join(shlex.quote(x) for x in tr))
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "updatedInput": {**inp, "command": new}}}))
        return 0
    if ev == "PostToolUse":
        dirty = {l[3:].strip().strip('"').split(" -> ")[-1] for l in git(wd, "status", "--porcelain").splitlines() if len(l) > 3}
        keep = [r for r in recs if r["f"] in dirty]
        with open(p, "w") as fh:
            fh.writelines(json.dumps(r) + "\n" for r in keep)
    return 0
