from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def unit_provenance(lw, branch):
    """The Agent/Model/Effort trailers that share/claude-hooks/provenance.py put on the branch's unit
    commits, each distinct set once, so the squash keeps who wrote the request (Bob, 2026-10-31)."""
    log = host.out(lw, "log", f"HEAD..refs/heads/{branch}", "--no-merges",
              "--format=%x00%(trailers:key=Agent,key=Model,key=Effort,unfold)")
    seen, lines = set(), []
    for rec in log.split("\0"):
        cur = {}
        for l in rec.splitlines() + ["Agent: "]:
            k, _, v = l.partition(": ")
            if k == "Agent" and cur.get("Agent"):
                key = (cur["Agent"], cur.get("Model", "unknown"), cur.get("Effort", "unknown"))
                if key not in seen:
                    seen.add(key); lines += [f"Agent: {key[0]}", f"Model: {key[1]}", f"Effort: {key[2]}"]
                cur = {}
            if k in ("Agent", "Model", "Effort") and v.strip():
                cur[k] = v.strip()
    return "".join(l + "\n" for l in lines)
