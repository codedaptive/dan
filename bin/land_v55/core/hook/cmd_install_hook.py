# cmd_install_hook: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_install_hook(team, a):
    common = Path(out(team.repo, "rev-parse", "--path-format=absolute", "--git-common-dir"))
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
