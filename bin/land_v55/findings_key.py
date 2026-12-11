from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def findings_key(team: Team, key: str | None) -> str | None:
    """The findings file a named key reads: under [land] v55 a published change's full ID when key is that ID or a
    unique prefix of it; otherwise (a feature, validation, no key) the key as given."""
    if not key or not team.v55:
        return key
    row = host.published_change(team, key)
    return row["change_id"] if row else key
