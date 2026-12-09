from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def existing_zone_folder(team: Team, command: str, zone: str) -> Path:
    """The zone's folder, <team.root>/zwt/<zone>. A missing one is made as a request cut makes it (see
    ensure_zone_folder), a library failure there exiting 1 as `<command> <zone>: <error>`; callers call this before taking
    any lock, so ensure's folder lock cannot deadlock. For zit the first-use add (and the widen) waits while ccwuji's
    folders lock is held (ensure_zone_folder wait=True, SPEC v5.5 §4 step 1); fold and squash fail at once on it, like
    any library failure. squash-withdraw instead dies (exit 5) on a missing folder: no
    code removes a zone folder, so a zone without one has never squashed and has no squash out to withdraw; making
    one would run the prepare and seed for nothing."""
    folder = team.root / "zwt" / zone
    if folder.is_dir():
        return folder
    if command == "squash-withdraw":
        host.die(f"{command} {zone}: no zone folder at {folder}")
    with host.jj_failures(f"{command} {zone}"):
        return host.ensure_zone_folder(team, zone, host.jj_config(team), wait=command == "zit")[0]
