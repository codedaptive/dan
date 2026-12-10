from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs

_V54 = ("PATROL: act on each line. IDLE WITH WORK or ASLEEP WITH WORK: send that lane its next queued request "
        "(sleep it first if it predates current settings). DEAD LEAD: tell the lane its lead is gone and to start a new "
        "one from the lead's worktree and the order. BLOCKED LEAD, RETRY WAIT LEAD or QUIET LEAD: the lead is alive; "
        "start no new lead in its folder. HANDED BACK LEAD: tell the lane to accept the return, or stage or close the "
        "row. LEAD NOT FOUND: ask the lane whether that lead still runs; it is not dead. SERIAL: tell the lane which "
        "queued requests touch different files and can run as parallel leads. BRANCHES: find whose they are; finished work's branches go "
        "(here and on GitHub), live work's get pushed. Lines: ")
# Under [land] v55 the backup copies live branches to refs/backup/<branch> on GitHub,
# so patrol's text never tells the orchestrator to push them.
_V55 = _V54.replace("(here and on GitHub), live work's get pushed.",
                    "(here and on GitHub); live work's are copied to refs/backup/* on GitHub, never pushed to its "
                    "branches.")


def patrol_preamble(t) -> str:
    """The patrol post's instructions up to its lines; v5.5 is one replace on v5.4, so the two cannot drift apart."""
    return _V55 if host.land_v55(t) else _V54
