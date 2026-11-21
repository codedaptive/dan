# landing_fix_note: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def landing_fix_note(team: Team, commit: str) -> str:
    """The FIX-FORWARD line for a test failure at a landing commit. Bob, Q-48 (creator #3848, 2026-11-11): the fix
    work order stays cut from integration and merges the failing landing commit when the cause lives only there.
    Orc-Moot #3976 read Stage 4 step 3 ('the coder never merges landing', a Stage 4 conflict rule) as forbidding it.
    own_base keeps Stage 3 on the fix's own commits after such a merge. Under [land] v55 there is no landing branch:
    the fix is a request in the squash's zone, whose folder already holds the published squash, so no note."""
    if team.v55:
        return ""
    return (f" If the cause is on {team.landing} and not in integration, merge {commit[:10]} into the fix tree "
            f"(Bob, Q-48): Stage 3 reviews only the fix's own commits.")
