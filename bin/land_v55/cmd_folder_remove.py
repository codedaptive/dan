from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_folder_remove(team, a):
    """Remove a request folder through jj and keep its record as <wo>.retired.json. With no live record, it also
    removes the folder of a retired record not yet removed, and records that in the retired record. Refused while
    queued, and unless --force for a missing folder, one with changes, or one git cannot read as its own work tree
    (its changes cannot be checked). A folder jj leaves behind because it no longer knows the workspace is deleted
    by remove_kept_tree; if the folder is still there afterwards, it dies and records nothing."""
    if not team.v55:
        host.die("folder-remove needs [land] v55")
    rec, retired = host.retired_folder_record(team, a.wo)
    if host.entry_path(team, a.wo):
        host.die(f"{a.wo} is queued: land-cancel it first")
    tree = host.Path(rec["tree"])
    if not tree.is_dir():
        if not a.force:
            host.die(f"{a.wo}: no folder at {tree}; --force removes the workspace and the record")
    elif not a.force:
        _refuse_changes(a.wo, tree, rec)
    cfg = host.jj_config(team)
    try:
        host.codeteam_jj.remove_folder(team.repo, rec["workspace"], config=cfg)
    except host.codeteam_jj.JjError as e:
        host.die(f"folder-remove {a.wo}: {e}", 1)
    if tree.is_dir():
        host.remove_kept_tree(team, rec, cfg)
    if host.os.path.lexists(tree):
        host.die(f"{a.wo}: {tree} is still there; nothing recorded")
    if retired is None:
        host.retire_request(team, rec, "folder-remove")
        return
    # retire_request writes nothing when only a retired record exists, so the removal is recorded here; the
    # record keeps its retired and any retired_reason.
    rec["removed_by"] = "folder-remove"
    rec["folder_removed"] = host.now()
    host.save_record(retired, rec)
    print(f"removed request folder {a.wo} ({rec['workspace']}) of retired record {retired.name}")


def _refuse_changes(wo, tree, rec):
    """Die when the folder has uncommitted changes, or when git does not read it as its own work tree (a kept folder
    whose git link jj dropped): there git would report a parent repository's status, or none."""
    top = host.git(tree, "rev-parse", "--show-toplevel", check=False)
    if top.returncode or host.Path(top.stdout.strip()).resolve() != tree.resolve():
        host.die(f"{wo}: cannot check for changes in {tree}; --force removes it")
    dirty = host.uncommitted(rec)
    if dirty:
        host.die(f"{wo}: uncommitted changes in {tree}; --force drops them:\n{dirty[:800]}")
