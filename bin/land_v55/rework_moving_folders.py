from __future__ import annotations

from pathlib import Path

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# One line for a folder's @: its change ID and commit ID, "discard" when it is empty with no description (jj drops
# such a change when its folder leaves it) else "keep", then each parent as <change ID>:<commit ID>. The commit IDs
# name a change only when it has gone divergent by the time it is put back (_visible_name).
_AT = ('change_id ++ " " ++ commit_id ++ " " ++ if(empty, if(description, "keep", "discard"), "keep") ++ " " ++ '
       'parents.map(|c| c.change_id() ++ ":" ++ c.commit_id()).join(" ")')


def rework_moving_folders(team: Team, zone: str, folder: Path, origin: str, key: str, change: str, cfg: Path,
                          relabel: dict) -> tuple:
    """Rework the zone's squash out (change) with relabel's keywords, under the ZIT lock the caller holds, moving this
    zone's idle request folders onto the reworked squash. Returns (made, running, moved): made is rework's squash,
    or None when it was not called; running names each request folder on the squash whose lead is working
    (lead_running) as "<workspace> (<tree>)"; moved names the workspaces moved.
    The folders on the squash are the workspaces whose working copies sit on change or its descendants, the set
    rework refuses on (FoldersOpen). No folder is moved under a working lead (SPEC v5.5 §7 step 1, §9 step 4): one
    whose open request record of this zone shows a running lead stops it all: nothing moves, no jj command runs in
    any request folder, and rework is not called; cmd_squash then exits 3 naming each such folder and its tree, and
    squash is run again once its lead hands back. Otherwise each request folder is set aside before rework, its @
    read (which snapshots an unsaved edit into it) and a new change made on origin, so rework's refusal does not see
    it; rework then folds, and jj rebases the folder's own commits, @ among them, onto the reworked squash with their
    change IDs kept, so its own commits and unsaved edits are kept. Each is put back, also when rework raises
    (_put_all_back). The squash is named by change_id(change), which a divergent squash out does not make a jj
    error, so rework's own Divergent refusal is the answer there. A workspace on the squash that is no request
    folder of this zone is left for rework's own refusal (exit 3, its wait line: run squash again once it has joined
    and zit has passed). Under history "ccwuji" rework alone runs and nothing moves."""
    jj = host.codeteam_jj

    def rework():
        return jj.rework(team.repo, folder, origin, key, config=cfg, lock=lambda path: host.nullcontext(), **relabel)

    if jj.history() == "ccwuji":
        return rework(), (), ()
    names = set(jj._log(folder, f"change_id({change}):: & working_copies() ~ @", jj._FOLDER_NAMES, cfg, None).split())
    records = names and [rec for _, rec in host.open_records(team)
                         if rec.get("zone") == zone and rec.get("workspace") in names]
    if not records:
        return rework(), (), ()
    running = [f"{rec['workspace']} ({rec['tree']})" for rec in records if host.lead_running(team, rec)]
    if running:
        return None, running, ()
    aside = []
    try:
        for rec in records:
            tree = Path(rec["tree"])
            at = jj._log(tree, "@", _AT, cfg, None).split()
            jj._jj(["new", origin], tree, cfg, None)
            aside.append((tree, at))
        made = rework()
    finally:
        _put_all_back(aside, folder, change, cfg)
    return made, (), [rec["workspace"] for rec in records]


def _put_all_back(aside: list[tuple[Path, list[str]]], folder: Path, squash: str, cfg: Path) -> None:
    """Put each folder set aside back on its @ (at: _AT's fields), trying every one even when one fails; then raise
    JjError naming each tree not put back, chained to the first failure. An @ with changes or a description is
    edited again; an empty, undescribed @ (dropped when the folder left it) is made again on its parents. Each is
    named by _visible_name, so the same rule holds whether rework returned or raised after its fold."""
    failed, first = [], None
    for tree, (at_change, at_commit, keep, *parents) in aside:
        try:
            if keep == "keep":
                argv = ["edit", _visible_name(folder, at_change, at_commit, squash, cfg)]
            else:
                argv = ["new", *dict.fromkeys(_visible_name(folder, *parent.split(":"), squash, cfg)
                                              for parent in parents)]
            host.codeteam_jj._jj(argv, tree, cfg, None)
        except host.codeteam_jj.JjError as e:
            failed.append(str(tree))
            first = first or e
    if failed:
        raise host.codeteam_jj.JjError(f"folders not put back after the rework: {', '.join(failed)}") from first


def _visible_name(folder: Path, change: str, commit: str, squash: str, cfg: Path) -> str:
    """The name to put a folder back on for a change read before rework, by its visible commits now (read in the zone
    folder): one, its change ID (rebased or untouched, the change ID still names it); none, the squash, as the fold
    took it; more than one (divergent), the commit ID read before rework, which a plain change ID would not name."""
    visible = host.codeteam_jj._log(folder, f"change_id({change})", 'commit_id ++ "\\n"', cfg, None).split()
    if len(visible) == 1:
        return change
    return commit if visible else squash
