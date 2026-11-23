from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def held_set(team: Team, change_id: str, zones: dict[str, str] | None, members: list[dict], cfg: Path) -> str | None:
    """The landing set (zone_set) of a batch member held after a skip (SPEC v5.5 §8), when members of that set have
    already landed in this batch (`members`, so still on integration): the set then goes back whole (§17 step 6).
    None for a held member in no set, or whose set has no member landed."""
    # Asked only once a set member has landed: without `zones`, member_set looks up the squash out, and that lookup
    # prints a refusal when no zone's squash out holds the change.
    if not any("v55_set" in member for member in members):
        return None
    name = host.member_set(team, change_id, zones, cfg)[1]
    # A member of no set carries no "v55_set", so get() gives None for it: None must not match those.
    return name if name is not None and any(member.get("v55_set") == name for member in members) else None
