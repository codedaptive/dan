# codechi:test zut
from types import SimpleNamespace

from dan.runtime.patrol import Patrol

V54 = (
    "PATROL: act on each line. IDLE WITH WORK or ASLEEP WITH WORK: send that lane its next queued request "
    "(sleep it first if it predates current settings). DEAD LEAD: tell the lane its lead is gone and to start a new "
    "one from the lead's worktree and the order. BLOCKED LEAD, RETRY WAIT LEAD or QUIET LEAD: the lead is alive; "
    "start no new lead in its folder. HANDED BACK LEAD: tell the lane to accept the return, or stage or close the row. "
    "LEAD NOT FOUND: ask the lane whether that lead still runs; it is not dead. "
    "SERIAL: tell the lane to start a lead for each queued request. "
    "BRANCHES: find whose they are; finished work's branches go "
    "(here and on GitHub), live work's get pushed. Lines: "
)
V55 = (
    "PATROL: act on each line. IDLE WITH WORK or ASLEEP WITH WORK: send that lane its next queued request "
    "(sleep it first if it predates current settings). DEAD LEAD: tell the lane its lead is gone and to start a new "
    "one from the lead's worktree and the order. BLOCKED LEAD, RETRY WAIT LEAD or QUIET LEAD: the lead is alive; "
    "start no new lead in its folder. HANDED BACK LEAD: tell the lane to accept the return, or stage or close the row. "
    "LEAD NOT FOUND: ask the lane whether that lead still runs; it is not dead. "
    "SERIAL: tell the lane to start a lead for each queued request. "
    "BRANCHES: find whose they are; finished work's branches go "
    "(here and on GitHub); live work's are copied to refs/backup/* on the backup mirror, never pushed to its branches. Lines: "
)


def test_patrol_preamble_distinguishes_backup_policy():
    patrol = Patrol(SimpleNamespace())
    assert patrol.patrol_preamble(SimpleNamespace(m={"land": {"v55": True}})) == V55
    assert patrol.patrol_preamble(SimpleNamespace(m={})) == V54
