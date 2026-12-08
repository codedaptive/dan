from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zit_cover_paths(team: Team, zone: str, folder: Path, zones: list[str]) -> list[str]:
    """The files a zit run in folder reads beyond the zone's folder: of the files at the tips of zone/<z> for each z
    in zones, unioned, those its zone checks' covers cover (zone_check_covers at level zone, asked in folder;
    covered_files, so directory and glob covers come out as the tip's files). A tip's commit id is read from git
    (refs/heads/zone/<z>), as zone_folder_paths reads it, and a zone without that branch adds no files. [] with no
    other call for a team that does not run ccjin (runs_ccjin) and under history "ccwuji", whose folders are not jj
    workspaces."""
    if not host.runs_ccjin(team) or host.codeteam_jj.history() == "ccwuji":
        return []
    covers = host.zone_check_covers(team, zone, folder, ["zone"])
    if not covers:
        return []
    cfg = host.jj_config(team)
    files: list[str] = []
    for name in zones:
        ref = host.git(team.repo, "rev-parse", "-q", "--verify", f"refs/heads/zone/{name}^{{commit}}", check=False)
        if not ref.returncode:
            files += host.codeteam_jj.file_list(team.repo, ref.stdout.strip(), config=cfg)
    return host.covered_files(covers, list(dict.fromkeys(files)))
