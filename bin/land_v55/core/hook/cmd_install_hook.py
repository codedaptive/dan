# cmd_install_hook: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_install_hook(team, a):
    common = Path(out(team.repo, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    wrote = install_union_logs(common, product_union_families(team))   # SPEC v5.5 §11 step 1; Kong #27343
    # Wuji's guard (ccwuji guard install) owns the refs; codeteam-land's config hook refuses every ccwuji land
    # ("only codeteam-land moves refs/heads/integration"), so it is removed, never written (creator hotfix
    # 2026-12-08, Mortar #27225/#27306: keep-sync's install-hook put it back after creator unset it).
    keys = r"^hook\.codeteam-land\."
    was_set = git(team.repo, "config", "--local", "--get-regexp", keys, check=False).stdout.strip()
    for key in ("hook.codeteam-land.event", "hook.codeteam-land.command"):
        git(team.repo, "config", "--local", "--unset-all", key, check=False)
    left = git(team.repo, "config", "--local", "--get-regexp", keys, check=False).stdout.strip()
    if left:
        raise SystemExit(f"history ccwuji: codeteam-land's config hook could not be removed: {left}")
    if not wrote and not was_set:       # the union logs were right and no hook key was set: nothing changed
        print("install-hook: already done")
        return
    print("history ccwuji: codeteam-land's config hook is not set; Wuji's guard holds the refs")
