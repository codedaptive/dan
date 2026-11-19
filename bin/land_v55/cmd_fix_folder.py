from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_fix_folder(team, a):
    """Cut Kong's fix folder on the change's current commit, beside his ledger (guard_ledger's order: exchange, then
    design, else exchange made), and print it with the removal to run after the fold. A commit ID that is not the
    current commit is warned of: the folder is on the current one, which Kong reviews again before approving."""
    host.require_v55("fix-folder", team)
    guard = team.c("kong", team.m.get("guard", "Kong"))
    parent = next((d for d in (team.root / "exchange" / guard, team.root / "design" / guard) if d.exists()),
                  team.root / "exchange" / guard)
    parent.mkdir(parents=True, exist_ok=True)
    with host.jj_failures(f"fix-folder {a.change}"):
        change, commit, folder, name = host.codeteam_jj.fix_folder(team.repo, parent, a.change,
                                                                  config=host.jj_config(team))
    print(f"folder: {folder}")
    print(f"workspace: {name}")
    print(f"commit: {commit}")
    print(f"change: {change}")
    if not a.change.strip("0123456789abcdef") and not commit.startswith(a.change):
        print(f"{a.change} is not the change's current commit; the folder is on {commit}: review it again before "
              "approving")
    print("after the fold, remove the workspace:")
    print(f"jj workspace remove {name}")
