from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_folder_remove(team, a):
    """Remove a request folder through jj and keep its record as <wo>.retired.json. With no live record, it also
    removes the folder of a retired record not yet removed, and records that in the retired record. Refused while
    queued, and for a missing folder or one with changes unless --force."""
    if not team.v55:
        host.die("folder-remove needs [land] v55")
    retired = team.wo_file(a.wo).with_suffix(".retired.json")
    from_retired = not team.wo_file(a.wo).exists() and retired.exists()
    rec = host.json.loads(retired.read_text()) if from_retired else team.wo(a.wo)
    if "workspace" not in rec:
        host.die(f"{a.wo} is not a request folder: wo-retire removes it")
    if "removed_by" in rec and from_retired:
        host.die(f"{a.wo} was already removed by {rec['removed_by']}")
    if host.entry_path(team, a.wo):
        host.die(f"{a.wo} is queued: land-cancel it first")
    tree = host.Path(rec["tree"])
    if not tree.is_dir():
        if not a.force:
            host.die(f"{a.wo}: no folder at {tree}; --force removes the workspace and the record")
    elif not a.force:
        dirty = host.uncommitted(rec)
        if dirty:
            host.die(f"{a.wo}: uncommitted changes in {tree}; --force drops them:\n{dirty[:800]}")
    cfg = host.jj_config(team)
    try:
        host.codeteam_jj.remove_folder(team.repo, rec["workspace"], config=cfg)
    except host.codeteam_jj.JjError as e:
        host.die(f"folder-remove {a.wo}: {e}", 1)
    if not from_retired:
        host.retire_request(team, rec, "folder-remove")
        return
    # retire_request writes nothing when only a retired record exists, so the removal is recorded here; the
    # record keeps its retired and any retired_reason.
    rec["removed_by"] = "folder-remove"
    rec["folder_removed"] = host.now()
    host.save_record(retired, rec)
    print(f"removed request folder {a.wo} ({rec['workspace']}) of retired record {retired.name}")
