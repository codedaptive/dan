from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_folder_remove(team, a):
    """Remove a request folder (remove_request_tree) and keep its record as <wo>.retired.json. With no live record, it also
    removes the folder of a retired record not yet removed, and records that in the retired record. Refused while
    queued, and unless --force for a missing folder, one with changes whose HEAD is in zone/<zone> (below), or one
    git cannot read as its own work tree (its changes cannot be checked). remove_request_tree removes the folder and dies, recording nothing, if it is
    still there afterwards; it also dies, keeping the folder, when the folder's guard file cannot be read for its
    security findings, and --force does not pass that. A folder gone_workspace names (a real directory with no .git
    entry) goes to retire_gone_workspace instead, with or without --force or --drop: it
    retires the record and deletes the folder only when it holds nothing but generated caches and build output
    (generated_cache).

    With --force and no --drop, a folder git reads as its own work tree that holds unsaved work (uncommitted, with
    except_records) is refused, with nothing saved or discarded, when its HEAD is not contained in its zone's branch
    zone/<zone> (its work never joined, so the removal would refuse it anyway). Otherwise that work is saved first,
    to the diff save_unsaved_diff writes under <land dir>/discarded/, whose path is printed; only then is the work
    inside its sparse paths discarded (git restore, then git clean), so the removal that follows finds nothing unsaved.

    With --drop (which needs a --reason), the folder must be a directory, even with --force: remove_request_tree
    runs Wuji's `folder remove --drop`, which removes a folder whose work never joined and keeps its tip under
    refs/wuji/dropped/; the reason is kept in the record as drop_reason."""
    if a.drop and a.reason is None:
        host.die("folder-remove --drop needs a --reason")
    if not team.v55:
        host.die("folder-remove needs [land] v55")
    rec, retired = host.retired_folder_record(team, a.wo)
    if host.entry_path(team, a.wo):
        host.die(f"{a.wo} is queued: land-cancel it first")
    tree = host.Path(rec["tree"])
    if host.gone_workspace(tree):
        host.retire_gone_workspace(team, rec, retired)
        return
    if not tree.is_dir():
        if a.drop:
            host.die(f"{a.wo}: no folder at {tree}; nothing to drop")
        if not a.force:
            host.die(f"{a.wo}: no folder at {tree}; --force removes the workspace and the record")
    elif not a.force:
        _refuse_changes(a.wo, tree, rec)
    elif not a.drop:
        _save_and_discard(team, a.wo, tree, rec)
    if a.drop:
        rec["drop_reason"] = a.reason
    try:
        host.remove_request_tree(team, rec, drop=a.drop)
    except host.codeteam_jj.JjError as e:
        host.die(f"folder-remove {a.wo}: {e}", 1)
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
    """Die when git does not read the folder as its own work tree (its changes cannot be checked), or when it has
    uncommitted changes."""
    if not host.own_work_tree(tree):
        host.die(f"{wo}: cannot check for changes in {tree}; --force removes it")
    dirty = host.uncommitted(rec)
    if dirty:
        host.die(f"{wo}: uncommitted changes in {tree}; --force saves them to a diff under discarded/ and "
                 f"discards them when its HEAD is in zone/<zone>, else --drop --reason drops them:\n{dirty[:800]}")


def _save_and_discard(team, wo, tree, rec):
    """Save the folder's unsaved work to a diff (save_unsaved_diff), then discard it inside the sparse paths. The diff
    is written before anything is discarded, so a failed write discards nothing. A folder git does not read as its
    own work tree, or one with no unsaved work, is left as it is. A folder with unsaved work whose HEAD is not
    contained in refs/heads/zone/<zone> (git merge-base --is-ancestor fails, as when the zone branch is missing) dies
    with code 1, as the removal's own refusal does, before anything is saved or discarded: Wuji's `folder remove`
    refuses a folder whose work never joined, and only --drop removes it."""
    if not host.own_work_tree(tree) or not host.uncommitted(rec, except_records=True):
        return
    zone = rec["zone"]
    if host.git(tree, "merge-base", "--is-ancestor", "HEAD", f"refs/heads/zone/{zone}", check=False).returncode:
        host.die(f"{wo}: its branch is not contained in zone/{zone}: its work never joined; nothing saved or "
                 f"discarded; --drop --reason removes it, keeping its tip and unsaved work under refs/wuji/dropped/", 1)
    print(f"{wo}: unsaved work saved to {host.save_unsaved_diff(team, rec)}")
    paths = rec.get("paths") or ["."]
    host.git(tree, "restore", "--source=HEAD", "--staged", "--worktree", "--", *paths)
    host.git(tree, "clean", "-fd", "--", *paths)
