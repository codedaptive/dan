# sync_integration: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def sync_integration(team: Team) -> bool:
    base = out(team.repo, "rev-parse", team.m.get("base", "main"))
    old = out(team.repo, "rev-parse", team.integration)
    if old == base:
        return False
    if not team.lab and (holders := integration_holders(team)):
        raise PromotionRefused("landing or integration is checked out in " + ", ".join(holders))
    if not ancestry(team)(old, base):
        raise PromotionRefused(f"{team.integration} is not an ancestor of base; refusing to overwrite it")
    result = git(team.repo, "update-ref", f"refs/heads/{team.integration}", base, old, check=False,
                 env=dict(os.environ, **{LAND_TOOL_ENV: "1"}))
    if result.returncode:
        raise PromotionRefused(f"could not sync {team.integration} to base: {result.stderr.strip()}")
    record_positions(team, {f"refs/heads/{team.integration}": base}, "sync-integration")
    return True
