import json
import os
import shlex

from dan.hooks.provenance.add_trailers import add_trailers
from dan.hooks.provenance.commit_dir import commit_dir
from dan.hooks.provenance.gitdir_of import gitdir_of
from dan.hooks.provenance.is_commit import is_commit
from dan.hooks.provenance.load import load
from dan.hooks.provenance.who import who

_EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
# A Backporter's commits are public release commits and carry plain messages, so they get no trailers. Both launchers
# set CODETEAM_SESSION to the assistant's manifest name (v1 write_launch_script in
# bin/land_v55/session/launch/write_launch_script.py; v2 write_launch_script in
# lib/dan/team/team_write_launch_script.py, bound as Team.write_launch_script in lib/dan/team/team.py),
# which is "Backporter" in moot, mortar and temperare (Orc-Codeteam-jj #6183).
_BACKPORTER = "Backporter"


def main(ctx):
    d = json.load(ctx.stdin)
    if ctx.env.get("CODETEAM_PROVENANCE_DEBUG"):
        ctx.ports.files.append(ctx.expand(ctx.env["CODETEAM_PROVENANCE_DEBUG"]), json.dumps({k: v for k, v in d.items() if k not in ("tool_input", "tool_response")}) + "\n")
    ev, tool = d.get("hook_event_name"), d.get("tool_name")
    inp = d.get("tool_input") or {}; cwd = d.get("cwd") or ctx.cwd
    agent = d.get("agent_type") or ""
    if ev == "PostToolUse" and tool in _EDIT_TOOLS:
        f = inp.get("file_path") or inp.get("notebook_path")
        if not f: return 0
        f = ctx.ports.files.realpath(f if os.path.isabs(f) else os.path.join(cwd, f))
        gd, top = gitdir_of(ctx, f)
        if not gd: return 0
        rec = {"f": os.path.relpath(f, top), **who(ctx, d, agent, top)}
        ctx.ports.files.append(os.path.join(gd, "codeteam-provenance.jsonl"), json.dumps(rec) + "\n")
        return 0
    if tool != "Bash" or not is_commit(inp.get("command", "")):
        return 0
    if ev == "PreToolUse" and ctx.env.get("CODETEAM_SESSION") == _BACKPORTER:
        return 0
    cmd = inp["command"]; wd = commit_dir(ctx, cmd, cwd); gd, top = gitdir_of(ctx, wd)
    if not gd: return 0
    p, recs = load(ctx, gd)
    if ev == "PreToolUse":
        groups = []
        if not recs:  # edited by Bash (sed, scripts) or nothing recorded: the committer is the writer
            recs = [who(ctx, d, agent, top)]
        for r in recs:
            g = (r["agent"], r.get("model", ""), r.get("effort", ""))
            if g not in groups: groups.append(g)
        tr = []
        for a, m, e in groups:
            tr += ["--trailer", f"Agent: {a}", "--trailer", f"Model: {m or 'unknown'}", "--trailer", f"Effort: {e or 'unknown'}"]
        br = ctx.branch(wd)
        if br: tr += ["--trailer", f"Worktree: {br}"]
        # the model may not write its own provenance
        new = add_trailers(cmd, " " + " ".join(shlex.quote(x) for x in tr))
        ctx.output(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "updatedInput": {**inp, "command": new}}}))
        return 0
    if ev == "PostToolUse":
        dirty = ctx.dirty_paths(wd)
        keep = [r for r in recs if r["f"] in dirty]
        ctx.ports.files.write(p, "".join(json.dumps(r) + "\n" for r in keep))
    return 0
