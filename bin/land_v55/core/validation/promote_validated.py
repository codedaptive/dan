# promote_validated: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def promote_validated(team: Team, C: str, row: dict) -> None:
    """Stage 7 on a passing validation; never under [land] v55, where the base moves at publish (G8)."""
    if team.v55 or not stage6_passed([row], C):
        return
    try:
        stage7(team, C)
    except PromotionRefused as ex:
        print(f"Stage 7 refused at {C[:10]}: {ex}", file=sys.stderr)
