from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def existing_zone_folder(team: Team, command: str, zone: str) -> Path:
    """The zone's folder, <team.root>/zwt/<zone>. A missing one is made as a request cut makes it (see
    ensure_zone_folder), a jj failure there exiting 1 as `<command> <zone>: <error>`; callers call this before taking
    any lock, so ensure's folder lock cannot deadlock. squash-withdraw instead dies (exit 5) on a missing folder: no
    code removes a zone folder, so a zone without one has never squashed and has no squash out to withdraw; making
    one would run the prepare and seed for nothing."""
    folder = team.root / "zwt" / zone
    if folder.is_dir():
        return folder
    if command == "squash-withdraw":
        host.die(f"{command} {zone}: no zone folder at {folder}")
    with host.jj_failures(f"{command} {zone}"):
        return host.ensure_zone_folder(team, zone, host.jj_config(team))[0]
