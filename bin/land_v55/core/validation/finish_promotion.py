# finish_promotion: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def finish_promotion(team: Team, record: dict) -> None:
    C, old = record["C"], record["old_integration"]
    base = team.m.get("base", "main")
    if out(team.repo, "rev-parse", "--abbrev-ref", "HEAD") != base:
        raise PromotionRefused(f"the base checkout {team.repo} is not on {base}")
    if not ancestry(team)(C, base):
        result = git(team.repo, "merge", "--ff-only", "-q", C, check=False,
                     env=dict(os.environ, **{LAND_TOOL_ENV: "1"}))
        if result.returncode:
            raise PromotionRefused(f"the base checkout {team.repo} could not move to {C[:10]}: "
                                   f"{(result.stderr or result.stdout).strip()[-400:]}")
        record_positions(team, {f"refs/heads/{base}": C}, "promote")
    sync_integration(team)
    team.log({"time": now(), "promote": C, "to": base})
    promoted_notices(team, old, C)
    after_promote(team, old, C)
    promotion_stamp(team, C, old)
    print(f"promoted {C[:10]} to {base}")
