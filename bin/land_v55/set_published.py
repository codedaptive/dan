from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def set_published(team: Team, landing_set: dict) -> bool:
    """Whether every member of the landing set has published its own squash since the set was named. The last
    member's publish ends the set (publish_landing calls end_set); the published log still decides for a set that
    outlived its publish. A member counts once a PUBLISHED_FILE row of its zone, timed at or after "named", names the
    member's work order in its "wos" (the squash its request joined into) or carries a change ID other than the one
    the set's "squashed" holds for the zone (a squash made after naming), so an older squash still landing when the
    set was named does not end it. A set record without "squashed" counts any such row of the member's zone."""
    named = host.dt.datetime.fromisoformat(landing_set["named"])
    squashed = landing_set.get("squashed", {})
    rows = [row for row in host.published_rows(team) if host.dt.datetime.fromisoformat(row["time"]) >= named]
    return all(any(row["zone"] == member["zone"]
                   and (member["wo"] in row.get("wos", ()) or row["change_id"] != squashed.get(member["zone"]))
                   for row in rows)
               for member in landing_set["members"])
