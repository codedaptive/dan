from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def land_cmd(t) -> str:
    """The team's landing command, the one place role text gets it."""
    return f"{host.TOOL_DIR / 'bin' / 'codeteam-land'} {t.manifest}"
