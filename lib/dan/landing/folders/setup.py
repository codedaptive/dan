from __future__ import annotations

from pathlib import Path

from dan.landing.folders.guards import require_v55
from dan.landing.folders.paths import zone_folder_paths
from dan.landing.folders.roots import root_file_paths
from dan.landing.folders.save_push_remote import save_push_remote
from dan.manifest.reader import runs_ccjin
from dan.landing.shared.commands import die, git, now
from dan.landing.shared.records import save_record
from dan.model.history import STATE_FOLDER
from dan.paths.old_stored_names import OLD_STORED
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def ensure_ccwuji_repo(ports: LandingPorts, team: Team) -> bool:
    """Set the repository up for ccwuji once; the marker ccwuji-setup.json, written once setup_repo returns, marks it
    done while the repository's .git (a folder, or a worktree's file) is still there. The setup is told whether the
    team runs ccjin (runs_ccjin), which picks the evidence a publish may prove itself with (ccjin-proven, else
    g7-passed); the integration team; the root files as root_file_paths gives them (a glob as its matches); each
    zone's folder paths, read at the base, less those (only listed paths are removed: a zone's "scripts/x" stays when
    "scripts" is a root file; orc's is ".", any other zone's is built from its own paths); and the build-output folders that exist in
    the repository, relative to it, since ccwuji stores each verbatim and every ccwuji folder is its own worktree.
    Once setup_repo returns, the setup unsets codeteam's config hook (hook.codeteam-land.event and .command) so
    Wuji's guard is the one guard (SPEC v5.5 §11 step 4), leaving the guard script file; an unset key (git exits 5)
    is fine, and any other failure stops the setup naming the key, with no marker. The spec puts this before the
    /.test-record* exclude, which setup_repo writes; the two do not depend on each other.
    Returns True when it set the repository up, False when the marker answered."""
    marker = team.dir / "ccwuji-setup.json"
    if ports.files.exists(marker) and ports.files.exists(team.repo / STATE_FOLDER["ccwuji"]):
        return False
    base = team.m.get("base", "main")
    ccjin = runs_ccjin(team)
    root_files = root_file_paths(ports, team)
    remote = save_push_remote(ports, team, pass_missing=True)
    ports.history.setup_repo(
        team.repo, base=base, integration=team.integration,
        zones={zone: [p for p in zone_folder_paths(ports, team, zone, None if zone == "orc" else team.zones[zone],
                                                        at=base)
                      if p not in root_files]
               for zone in ports.v55_zones(team)},
        root_files=root_files,
        build_dirs=[p.relative_to(Path(team.repo)).as_posix() for p in ports.build_dirs(team.repo)],
        runs_ccjin=ccjin, **({"checkpoint_remote": remote} if remote is not None else {}))
    for key in (OLD_STORED.hook_config_prefix + "event", OLD_STORED.hook_config_prefix + "command"):
        if git(ports, team.repo, "config", "--local", "--unset", key, check=False).returncode not in (0, 5):
            die(ports, f"setup: git config --unset {key} failed in {team.repo}; Wuji's guard is not the one guard")
    save_record(ports, marker, {"time": now(ports)})
    return True


def cmd_ensure_ccwuji(ports: LandingPorts, team, a):
    require_v55(ports, "ensure-ccwuji", team)
    if ensure_ccwuji_repo(ports, team):
        print(f"ensure-ccwuji: set up {team.repo}")
    else:
        print("ensure-ccwuji: already done")
