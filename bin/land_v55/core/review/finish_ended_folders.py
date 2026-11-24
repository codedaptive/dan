# finish_ended_folders: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def finish_ended_folders(team: Team) -> None:
    """Join or abandon each request folder whose lead has ended without joining. No lead pid is recorded for a request
    folder, so a lead has ended when its folder is idle past [land].idle_hours (6): the newest of clean_idle's git and
    jj readings, and a folder neither can read is left. Its work committed (a commit of its own past its zone, and no
    uncommitted change but the zone tool's test records) is joined, once more when the zone had moved (join's exit
    GATE); a conflict or any other exit leaves the folder, named on one line. Otherwise the folder is removed and its
    record retired as "abandoned"; a removal jj or the tool refuses leaves it, named on one line. Sends no message.
    Live v5.5 records only, never a joined, landing set member's or held one."""
    limit = float(team.c("idle_hours", 6)) * 3600
    cfg = None
    for f in (team.dir / "wo").glob("*.json"):
        rec = _finish_ended_folders_record(f)
        if rec is None:
            continue
        cfg = cfg or jj_config(team)
        last = _clean_idle_newest(Path(rec["tree"]), cfg)
        if last is None or time.time() - last <= limit:
            continue
        try:
            if _finish_ended_folders_committed(rec, cfg):
                _finish_ended_folders_join(team, rec["wo"])
            else:
                remove_request_tree(team, rec, cfg)
                retire_request(team, rec, "abandoned")
        except codeteam_jj.JjError as ex:
            print(f"kept {rec['wo']}: {ex}")
        except SystemExit as ex:      # die() wrote its reason to stderr
            print(f"kept {rec['wo']}: exit {ex.code}")


def _finish_ended_folders_record(f):
    """The live request folder record in `f` that may be finished, or None (also when it vanishes or is torn as it
    is read: retired or being written)."""
    if f.name.endswith((".landed.json", ".retired.json")):
        return None
    try:
        rec = json.loads(f.read_text())
    except (FileNotFoundError, ValueError):
        return None
    if "workspace" not in rec or any(rec.get(k) for k in ("joined", "v55_set", "held")):
        return None
    return rec if Path(rec["tree"]).is_dir() else None


def _finish_ended_folders_committed(rec, cfg):
    """Whether the folder has no uncommitted work and a commit of its own past its zone."""
    return not uncommitted(rec, except_records=True) and \
        bool(codeteam_jj._log(rec["tree"], f"{rec['bookmark']}..@-", "commit_id", cfg, None).strip())


def _finish_ended_folders_join(team, wo):
    """Join the folder, once more when the first join only rebased it onto its moved zone."""
    code = _finish_ended_folders_join_exit(team, wo)
    if code == GATE:
        code = _finish_ended_folders_join_exit(team, wo)
    if code:
        print(f"kept {wo}: join exit {code}")


def _finish_ended_folders_join_exit(team, wo):
    """cmd_join's exit code: 0 when it joined."""
    try:
        cmd_join(team, SimpleNamespace(wo=wo))
    except SystemExit as ex:
        return ex.code
    return 0
