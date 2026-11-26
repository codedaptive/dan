from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def set_published(team: Team, landing_set: dict) -> bool:
    """Whether every member zone of the landing set has published since the set was named. The last member's publish
    ends the set (publish_landing calls end_set); the published log still decides for a set that outlived its
    publish. A member's squash lands only with its set, so a member zone's publish after naming is the set's."""
    named = host.dt.datetime.fromisoformat(landing_set["named"])
    published = {row["zone"] for row in host.published_rows(team)
                 if host.dt.datetime.fromisoformat(row["time"]) >= named}
    return all(member["zone"] in published for member in landing_set["members"])
