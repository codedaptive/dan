from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_folder_remove(team, a):
    """Remove a request folder through jj and keep its record as <wo>.retired.json. Refused while queued, and for a
    missing folder or one with changes unless --force. Before the removal the security findings in the folder's guard
    file are raised to the orchestrator, and held for the zone's next publish when the folder was joined
    (raise_security_findings)."""
    if not team.v55:
        host.die("folder-remove needs [land] v55")
    rec = team.wo(a.wo)
    if "workspace" not in rec:
        host.die(f"{a.wo} is not a request folder: wo-retire removes it")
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
    host.raise_security_findings(team, rec)
    try:
        host.codeteam_jj.remove_folder(team.repo, rec["workspace"], config=cfg)
    except host.codeteam_jj.JjError as e:
        host.die(f"folder-remove {a.wo}: {e}", 1)
    host.retire_request(team, rec, "folder-remove")
