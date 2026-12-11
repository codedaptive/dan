# check_promotion: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def check_promotion(team: Team, C: str) -> None:
    T = move_tip(team)
    if T is not None and C != T and not ancestry(team)(T, C):
        raise PromotionRefused(f"{C} is before the v5.4 move-over tip {T}")
    if C in set_inner_commits(team):
        raise PromotionRefused(f"{C[:10]} is inside a --with set's landing; only the set's last commit holds all of it")
    if not stage6_passed(stage_rows(team, validation_rows(team), T), C):
        raise PromotionRefused(f"{C} has no passing Stage 6 validation; every test must pass")
    if blocked := unfixed_failures(C, all_findings(team), landed_hashes(team), ancestry(team)):
        raise PromotionRefused(f"{C} has test failures not fixed at or before it: {', '.join(blocked)}")
    if not ancestry(team)(C, team.landing):
        raise PromotionRefused(f"{C[:10]} is not on {team.landing}")
    if not team.lab and (holders := integration_holders(team)):
        raise PromotionRefused("landing or integration is checked out in " + ", ".join(holders))
    if out(team.repo, "rev-parse", "--abbrev-ref", "HEAD") != team.m.get("base", "main"):
        raise PromotionRefused(f"the base checkout {team.repo} is not on {team.m.get('base', 'main')}")
