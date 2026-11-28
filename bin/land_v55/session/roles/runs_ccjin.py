from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def runs_ccjin(t) -> bool:
    """A ccjin team: jin.toml is in the manifest's [land] root_files, the same test carry_receipts.py and
    plan_findings.py make."""
    return "jin.toml" in ((t.m.get("land") or {}).get("root_files") or [])
