from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def partner_folders_home(team: Team, zone: str, zone_set: dict | None, cfg: Path) -> None:
    """Before a landing set member's squash (SPEC v5.5 §17 step 4), put each partner zone's folder that a G4 run left
    on its merge back on its own zone (zone/<partner>), as that run's restore would have (§17 step 4): a zit killed
    before its restore leaves the folder's working copy on the merge, which sits on this zone's work, so a fold into
    the squash out would wait on it for good (a first squash leaves it in place). A partner whose ZIT lock is held
    (its zit, join or squash is running) is left alone (§9 step 3: a ZWT running ZITs is moved when they finish):
    the lock is tried, never waited on, as this squash already holds its own zone's. Only an empty working copy on a
    merge (two or more parents) is put back; one with changes, or one on a single commit (zone/<partner> or an older
    commit of it), is left, and the squash then names any folder still open on its work. Request folders are never
    touched. A zone in no set (zone_set None) returns before any jj call."""
    if not zone_set:
        return
    for partner in zone_set["partners"]:
        folder = team.root / "zwt" / partner
        if not folder.is_dir():
            continue
        try:
            with host.codeteam_jj.zit_lock(team.repo, f"zone/{partner}", lock=host.try_exclusive):
                _home(folder, partner, cfg)
        except BlockingIOError:
            continue


def _home(folder: Path, partner: str, cfg: Path) -> None:
    """Put the folder on a new change on zone/<partner> when its working copy is empty and has two or more parents,
    the shape a G4 merge leaves."""
    state = host.codeteam_jj._log(folder, "@", 'if(empty, "empty", "changed") ++ " " ++ '
                                  'parents.map(|c| c.commit_id()).join(" ")', cfg, None).split()
    if state[0] == "empty" and len(state) > 2:
        host.codeteam_jj.put_folder_on(folder, f"zone/{partner}", config=cfg)
