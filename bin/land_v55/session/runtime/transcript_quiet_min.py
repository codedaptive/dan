from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def transcript_quiet_min(e, now):
    tr = e.get("transcript")
    return (now - host.Path(tr).stat().st_mtime) / 60 if tr and host.Path(tr).exists() else None
