from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zone_at_base(team: Team, zone: str, base: str, folder: Path | None) -> bool:
    """Whether the zone is already on base: base is an ancestor of team.repo's zone/<zone> branch and, when folder is
    not None, of the folder's HEAD (git merge-base --is-ancestor exits 0 for each). Such a zone has nothing to move, so
    move_zones_onto leaves it out of every call when it also has no squash out and is not published, marked or
    held. Any nonzero exit answers False (git exits 128 in a folder that is not a repository); so does an OSError, which
    a missing repo or folder gives, since git never starts there, and git that cannot run. A False zone goes to the
    move."""
    reads = [(team.repo, f"refs/heads/zone/{zone}")] + ([(folder, "HEAD")] if folder is not None else [])
    try:
        return not any(host.git(cwd, "merge-base", "--is-ancestor", base, rev, check=False).returncode
                       for cwd, rev in reads)
    except OSError:
        return False
