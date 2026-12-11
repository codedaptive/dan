from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def base_recipients(t):
    """Who hears that the base branch moved: tier_recipient(t), and each managed
    backporter, whose role ships the base when that PUSHED lands on General. An
    external backporter is told on its own channel instead (cmd_promote)."""
    ships = [x for x, a in t.assistants.items()
             if t.managed(x) and a.get("role", x).lower() == "backporter"]
    return ",".join([host.tier_recipient(t), *ships])
