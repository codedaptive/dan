# cmd_install_hook: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_install_hook(team, a):
    common = Path(out(team.repo, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    if codeteam_jj.history() == "ccwuji":
        # Under ccwuji, Wuji's guard (ccwuji guard install) owns the refs; this jj-era hook refuses every ccwuji land
        # ("only codeteam-land moves refs/heads/integration"), so it is removed, never written (creator hotfix
        # 2026-12-08, Mortar #27225/#27306: keep-sync's install-hook put it back after creator unset it).
        git(team.repo, "config", "--local", "--unset-all", "hook.codeteam-land.event", check=False)
        git(team.repo, "config", "--local", "--unset-all", "hook.codeteam-land.command", check=False)
        print("history ccwuji: codeteam-land's config hook removed; Wuji's guard holds the refs")
        return
    install_union_logs(common, product_union_families(team))
    h = common / "codeteam-land-guard"
    refs = guarded_refs(team)
    allowed = " ".join(team.c("allow_committers", []))
    text = (HOOK.replace("GUARD_CASE", "|".join(f"*{r}*" for r in refs))
            .replace("GUARDED", " ".join(refs)).replace("ALLOWED", allowed)
            .replace("TOOL_RULE", "" if team.lab else
                     f'[ "${{{LAND_TOOL_ENV}}}" = "1" ] || {{ echo "refused: only codeteam-land moves $ref" >&2; exit 1; }}')
            .replace("MOVE_RULE", hook_move_rule(team)))
    h.write_text(text)
    h.chmod(0o755)
    git(team.repo, "config", "--local", "hook.codeteam-land.event", "reference-transaction")
    git(team.repo, "config", "--local", "hook.codeteam-land.command", str(h))
    old = common / "hooks" / "reference-transaction"
    if old.exists() and "codeteam-land" in old.read_text():
        old.unlink()                                  # the first version's file hook
    print(f"installed {h} (config hook) guarding {', '.join(refs)}" + (f"; direct commits allowed for: {allowed}" if allowed else ""))
