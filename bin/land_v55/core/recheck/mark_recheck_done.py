# mark_recheck_done: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def mark_recheck_done(team: Team, index: int, when: str) -> None:
    with Lock(team):
        _mark_recheck_done_unlocked(team, index, when)
