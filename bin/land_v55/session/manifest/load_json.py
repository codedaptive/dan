from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def load_json(p: Path, default):
    return host.json.loads(p.read_text()) if p.exists() else default
