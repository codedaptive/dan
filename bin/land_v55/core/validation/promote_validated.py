# promote_validated: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def promote_validated(team: Team, C: str, row: dict) -> None:
    """Stage 7 on a passing validation; never under [land] v55, where the base moves at publish (G8). Under v55 on a
    release team (release_team), C's first passing row sends each backporter seat one REQUEST naming the release
    command, and nothing waits for it (SPEC v5.5 §12 step 5); a failed send is one stderr line."""
    if team.v55:
        if release_team(team) and row["result"] == "pass" and sum(
                r.get("commit") == C and r.get("result") == "pass" for r in validation_rows(team)) == 1:
            _request_release(team, C)
        return
    if not stage6_passed([row], C):
        return
    try:
        stage7(team, C)
    except PromotionRefused as ex:
        print(f"Stage 7 refused at {C[:10]}: {ex}", file=sys.stderr)


def _request_release(team: Team, C: str) -> None:
    text = (f"G9 (validate-run) passed {C} on {team.m.get('base', 'main')}; release it: "
            f"codeteam-land {team.manifest} release {C}")
    for seat in backporter_seats(team):
        # spawn reports a failed start itself; what notify can still raise is a [land].notify template it cannot
        # format, and the validation has happened either way.
        try:
            team.notify(seat, "REQUEST", text)
        except (KeyError, IndexError, ValueError) as ex:
            print(f"release REQUEST to {seat} not sent at {C[:10]}: {ex!r}", file=sys.stderr)
