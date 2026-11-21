import os

_NONCODE_EXT = (".md", ".txt", ".rst", ".toml", ".yaml", ".yml", ".json", ".jsonl", ".csv", ".log", ".out", ".ini",
               ".cfg", ".conf", ".plist", ".xml", ".html", ".lock", ".resolved", ".env", ".sql", ".diff", ".patch")
_NONCODE_DIRS = ("docs", "doc", ".claude", "ledger", "scratchpad", "reports", ".git", "node_modules", "cargo-target",
                "target", ".build", "build", "dist", "fixtures", "golden")
_NONCODE_TYPES = {"md", "markdown", "txt", "toml", "yaml", "json", "csv", "log", "config", "xml", "html"}


def code_target(paths, opts, globs=()):
    if any(o.startswith("--type=") and o.split("=", 1)[1] in _NONCODE_TYPES for o in opts):
        return False
    globs = list(globs) + [o.split("=", 1)[1] for o in opts if o.startswith(("--glob=", "--iglob=", "--include="))]
    if globs and all(any(g.rstrip("'\"").endswith(e) for e in _NONCODE_EXT) for g in globs):
        return False
    if not paths:
        return True
    for p in paths:
        q = p.rstrip("/")
        if q.endswith(_NONCODE_EXT) or q in ("-",) or q.startswith(("/tmp", "/var", "/dev")):
            continue
        parts = [x for x in q.split("/") if x]
        if any(x in _NONCODE_DIRS for x in parts) or "/.claude/projects" in os.path.expanduser(q):
            continue
        return True
    return False
