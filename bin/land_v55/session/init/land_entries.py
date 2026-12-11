from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def land_entries(t) -> list[list[str]]:
    """The codeteam-land verbs init runs for docs/new-team.md step 10a, in order: none unless [land] enabled = true;
    then ensure-ccwuji (only under [land] v55 = true), install-hook, alpha-install and service install. alpha-install
    is listed for every landing team because land itself decides whether the team has a validation tier."""
    land = t.m.get("land") or {}
    if not land.get("enabled"):
        return []
    return [*([["ensure-ccwuji"]] if land.get("v55") else []), ["install-hook"], ["alpha-install"],
            ["service", "install"]]
