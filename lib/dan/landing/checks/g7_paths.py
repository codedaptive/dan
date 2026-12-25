from __future__ import annotations

import dan.landing.landing.membership as landing_membership


def g7_paths(rec: dict) -> list[str]:
    members = landing_membership.landing_members(rec)
    tested = {path for member in members if "no_build" not in member for path in member["changed"]}
    comment_only = {path for member in members if "no_build" in member for path in member["changed"]} - tested
    return [path for path in rec["changed"] if path not in comment_only]
