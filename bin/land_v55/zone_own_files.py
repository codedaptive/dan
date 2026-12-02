from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zone_own_files(team: Team, folder: Path, zone: str, cfg: Path, listed: list[str]) -> list[str]:
    """The files the zone's own commits since its origin (the newest base commit in zone/<zone>'s ancestry) added or
    changed, in jj's diff order: those zone/<zone>'s file list (listed) still holds, so a deleted file drops out, and
    that path_owner gives to zone or to no zone. A path another zone owns is dropped, and so is a tied one ("orc"):
    when the zone is one of the tied zones its own owns entry already puts the path in its folder; when it is not,
    the path belongs to other zones."""
    changed = host.codeteam_jj._jj(["--ignore-working-copy", "diff", "--name-only", "--from",
                                    host.zone_origin(team, zone), "--to", f"zone/{zone}"], folder, cfg,
                                   None).stdout.splitlines()
    present = set(listed)
    return [path for path in changed if path in present and host.path_owner(team, path) in (zone, None)]
