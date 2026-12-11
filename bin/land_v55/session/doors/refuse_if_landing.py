from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def refuse_if_landing(t: Team, what: str, then: str | None = None) -> None:
    """Refuse this command when [land] is enabled; branch flow v5 uses codeteam-land instead
    (Bob, 2026-11-06; spec v5 §10). An optional message replaces the default land instruction."""
    if (t.m.get("land") or {}).get("enabled"):
        if then is None:
            then = f"Queue a finished work order with: codeteam-land {t.manifest} land <work order>"
        host.sys.exit(f"{what} is off for this team: it lands with codeteam-land (spec v5). {then}")
