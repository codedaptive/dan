# codechi:test zut
from types import SimpleNamespace

from dan.runtime.patrol import Patrol

V55 = (
    "PATROL: act on each line. IDLE WITH WORK or ASLEEP WITH WORK: send that lane its next queued request "
    "(sleep it first if it predates current settings). DEAD LEAD: tell the lane its lead is gone and to start a new "
    "one from the lead's worktree and the order. BLOCKED LEAD, RETRY WAIT LEAD or QUIET LEAD: the lead is alive; "
    "start no new lead in its folder. HANDED BACK LEAD: tell the lane to accept the return, or stage or close the row. "
    "LEAD NOT FOUND: ask the lane whether that lead still runs; it is not dead. "
    "SERIAL: tell the lane to start a lead for each queued request. "
    "BRANCHES: find whose they are; finished work's branches go (here and on GitHub); live work's are copied to "
    "refs/backup/* on the team's backup mirror (the private mirror when mirror_remote is blank), never pushed to its "
    "branches; they are not copied when backups are off (mirror_remote none) or the mirror is refused (it names origin, "
    "is a name with no configured remote, or has origin's URL). Lines: "
)


def test_patrol_preamble_names_backup_mirror_cases():
    patrol = Patrol(SimpleNamespace())
    assert patrol.patrol_preamble() == V55
