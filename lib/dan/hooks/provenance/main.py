import json
import os
import shlex

from dan.hooks.provenance.add_trailers import add_trailers
from dan.hooks.provenance.commit_dir import commit_dir
from dan.hooks.provenance.gitdir_of import gitdir_of
from dan.hooks.provenance.is_commit import is_commit
from dan.hooks.provenance.load import load
from dan.hooks.provenance.who import who
from dan.hooks.patch_paths import patch_paths
from dan.hooks.tool_kind import tool_kind
from dan.paths.env_name import env_name

_BACKPORTER = "Backporter"


def main(ctx):
    d = json.load(ctx.stdin)
    if ctx.env.get(env_name("CODETEAM_PROVENANCE_DEBUG")):
        ctx.ports.files.append(ctx.expand(ctx.env[env_name("CODETEAM_PROVENANCE_DEBUG")]), json.dumps({k: v for k, v in d.items() if k not in ("tool_input", "tool_response")}) + "\n")
    ev, tool = d.get("hook_event_name"), d.get("tool_name")
    inp = d.get("tool_input") or {}; cwd = d.get("cwd") or ctx.cwd
    agent = d.get("agent_type") or ""
    kind = tool_kind(tool)
    if ev == "PostToolUse" and kind == "write":
        _record(ctx, d, agent, cwd, inp.get("file_path") or inp.get("notebook_path"))
        return 0
    if ev == "PostToolUse" and kind == "patch":
        for f in patch_paths(inp.get("command") or ""):
            _record(ctx, d, agent, cwd, f)
        return 0
    if kind != "shell" or not is_commit(inp.get("command", "")):
        return 0
    if ev == "PreToolUse" and ctx.env.get(env_name("CODETEAM_SESSION")) == _BACKPORTER:
        return 0
    cmd = inp["command"]; wd = commit_dir(ctx, cmd, cwd); gd, top = gitdir_of(ctx, wd)
    if not gd: return 0
    p, recs = load(ctx, gd)
    if ev == "PreToolUse":
        groups = []
        if not recs:
            recs = [who(ctx, d, agent, top)]
        for r in recs:
            g = (r["agent"], r.get("model", ""), r.get("effort", ""))
            if g not in groups: groups.append(g)
        tr = []
        for a, m, e in groups:
            tr += ["--trailer", f"Agent: {a}", "--trailer", f"Model: {m or 'unknown'}", "--trailer", f"Effort: {e or 'unknown'}"]
        br = ctx.branch(wd)
        if br: tr += ["--trailer", f"Worktree: {br}"]
        new = add_trailers(cmd, " " + " ".join(shlex.quote(x) for x in tr))
        ctx.output(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "updatedInput": {**inp, "command": new}}}))
        return 0
    if ev == "PostToolUse":
        dirty = ctx.dirty_paths(wd)
        keep = [r for r in recs if r["f"] in dirty]
        ctx.ports.files.write(p, "".join(json.dumps(r) + "\n" for r in keep))
    return 0


def _record(ctx, d, agent, cwd, f):
    if not f:
        return
    f = ctx.ports.files.realpath(f if os.path.isabs(f) else os.path.join(cwd, f))
    gd, top = gitdir_of(ctx, f)
    if gd:
        rec = {"f": os.path.relpath(f, top), **who(ctx, d, agent, top)}
        ctx.ports.files.append(os.path.join(gd, "codeteam-provenance.jsonl"), json.dumps(rec) + "\n")
