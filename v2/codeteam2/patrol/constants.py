"""What the loop reads of the patrol beside its findings: the text the lines ride under, and which kinds wake."""

TEXT = ("PATROL (codeteam, riding along): act on each line. IDLE WITH WORK or ASLEEP WITH WORK: send that lane "
        "its next queued request. DEAD LEAD: tell the lane its lead is gone and to start a new one from the lead's "
        "worktree and the order. SERIAL: tell the lane which queued requests touch different files and can run as "
        "parallel leads. BRANCHES: find whose they are; finished work's branches go (here and on GitHub), live "
        "work's get pushed. Lines: ")

WAKES = ("STALLED WORK ORDER", "ASLEEP WITH WORK", "IDLE WITH WORK", "DEAD LEAD",
         "REVIEW WAITING", "TEAM IDLE WITH WORK", "SQUASH HELD",
         "LANDING REFUSED", "STALLED WAIT", "ABSENT WITH MAIL", "NOT TAKEN UP")  # findings that wake the orchestrator
