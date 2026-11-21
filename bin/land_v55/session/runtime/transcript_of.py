from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def transcript_of(cwd, sid):
    import re as _re
    slug = _re.sub(r"[^A-Za-z0-9]", "-", str(cwd))
    return host.Path.home() / ".claude" / "projects" / slug / f"{sid}.jsonl"
