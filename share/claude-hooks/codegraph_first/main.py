import json
import os
import re
import sys

from codegraph_first.asked_codegraph import asked_codegraph
from codegraph_first.defn import DEFN
from codegraph_first.examine import examine
from codegraph_first.log import log
from codegraph_first.segments import segments
from codegraph_first.worktree_of import worktree_of

_MARK = "codegraph-checked"
# Roles without the CodeGraph tools (they run make and read logs): never stopped.
_NO_CODEGRAPH = {"test-runner", "bench-runner"}


def main():
    try:
        d = json.load(sys.stdin)
        if d.get("tool_name") != "Bash":
            return 0
        cmd = (d.get("tool_input") or {}).get("command", "")
        cwd = d.get("cwd") or os.getcwd()
        if "/devlop/team-" not in os.path.realpath(cwd) and "/devlop/team-" not in cmd:
            return 0
        if (d.get("agent_type") or "") in _NO_CODEGRAPH:
            return 0
        if _MARK in cmd:
            # What the marker let through, and whether CodeGraph was asked first (Bob, 2026-11-06: agents marked
            # 188 commands in the first hours and were stopped 59 times).
            pats = [x for x in (examine(w, p) for w, p in segments(re.sub(r"<<-?\s*'?(\w+)'?.*?\n\1\b", "", cmd, flags=re.S))) if x]
            n, ago = asked_codegraph(d)
            why = cmd.split(_MARK, 1)[1].lstrip(":").strip()[:200]
            log("marked", d, pats[0] if pats else None, {"would_stop": bool(pats), "why": why, "codegraph_calls": n,
                                                          "last_codegraph_s_ago": ago, "command": cmd[:300]})
            return 0
        for words, piped in segments(re.sub(r"<<-?\s*'?(\w+)'?.*?\n\1\b", "", cmd, flags=re.S)):
            pat = examine(words, piped)
            if pat:
                log("stopped", d, pat)
                m = DEFN.match(pat.strip())
                name = m.group(4) if m else re.sub(r"\\b|\\<|\\>|\^|\$", "", pat).rstrip("(\\")
                if not m and len([x for x in re.split(r"\\?\|", name) if x]) > 1:
                    name = [x for x in re.split(r"\\?\|", name) if x][0]
                last = name.split("::")[-1].split(".")[-1]
                wt = worktree_of(cwd, cmd)
                print(f"CodeGraph first: `{os.path.basename(words[0])}` for `{pat}` is a text search for a code symbol. "
                      f"Ask CodeGraph, which answers with the enclosing symbol, real call edges and the source, so no "
                      f"file reads follow:\n"
                      f"  every occurrence, grouped by the symbol it sits in: codegraph grep '{name}' -p {wt}"
                      f"  (MCP: mcp__codegraph__codegraph_grep)\n"
                      f"  who calls it: codegraph callers {last} -p {wt}  (MCP: codegraph_callers)\n"
                      f"  its source, callers and callees: codegraph node {last} -p {wt}  (MCP: codegraph_node)\n"
                      f"If you have asked CodeGraph and still need this text search (a string, a generated file, something "
                      f"the index cannot see), run the same command with `# {_MARK}: <why>` at the end. rg for docs, "
                      f"config, logs and prose needs no marker.", file=sys.stderr)
                return 2
    except Exception:
        return 0
    return 0
