from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def covered_root_files(team: Team, zone: str, folder: Path) -> list[str]:
    """The top-level files (no "/") at zone/<zone>'s tip that the covers of the zone's unit and zone checks cover
    (zone_check_covers asked in folder, the zone folder; covered_files): a check covering "package" reads the root's
    .gitignore, LICENSE and the like, so ccjin refuses a folder without them. They are files, not another lane's
    folders, so a request folder keeps them. The tip's commit id is read from git (refs/heads/zone/<zone>), as
    zone_folder_paths reads it; a zone without that branch gives none. [] with no other call for a team that does
    not run ccjin (runs_ccjin) and under history "mr"."""
    if not host.runs_ccjin(team) or host.codeteam_jj.history() == "mr":
        return []
    covers = host.zone_check_covers(team, zone, folder, ["unit", "zone"])
    ref = host.git(team.repo, "rev-parse", "-q", "--verify", f"refs/heads/zone/{zone}^{{commit}}", check=False)
    if not covers or ref.returncode:
        return []
    files = host.codeteam_jj.file_list(team.repo, ref.stdout.strip(), config=host.jj_config(team))
    return host.covered_files(covers, [path for path in files if "/" not in path])
