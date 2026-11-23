from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def contract_consumers(team: Team, paths: list[str]) -> set[str]:
    """The team's zones that consume a [land.contracts] pattern one of paths matches, exactly or by fnmatch.

    A contract file (spec v5 §4: a schema, file format, config key or wire protocol) runs every consumer's tests
    whatever else the path reaches; reach and g7_owner_zones both join these zones. A listed consumer that is not
    one of the team's zones is left out."""
    return {zone for pattern, consumers in (team.cfg.get("contracts") or {}).items()
            if any(path == pattern or host.fnmatch.fnmatch(path, pattern) for path in paths)
            for zone in consumers if zone in team.zones}
