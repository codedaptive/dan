"""What the loop reads of the patrol beside its findings: the text the lines ride under, and which kinds wake."""

TEXT = ("PATROL (codeteam, riding along): act on each line. IDLE WITH WORK or ASLEEP WITH WORK: send that lane "
        "its next queued request. DEAD LEAD: its records show the lead ended; tell the lane to start a new one in the "
        "same folder from what that folder holds and the order. BLOCKED LEAD: the lead is alive and waits on a "
        "command, a build-queue job or a helper of its own; start no new lead in that folder (it would overwrite "
        "the working copy). LEAD IN RETRY WAIT: the lead is alive, waiting out an API retry; start no new lead in "
        "that folder. QUIET LEAD: its records do not show the lead ended; start no new lead in that folder. "
        "HANDED BACK LEAD: the lead finished; the lane takes up its hand-back. LEAD NOT FOUND: ask the lane whether "
        "that row's lead still runs. SERIAL: tell the lane to start a lead now for every queued request. BRANCHES: "
        "find whose they are; finished work's branches go (here and on GitHub); live work's are copied hourly to "
        "refs/backup/* on GitHub, never pushed to its branches. Lines: ")

WAKES = ("STALLED WORK ORDER", "ASLEEP WITH WORK", "IDLE WITH WORK", "DEAD LEAD",
         "TEAM IDLE WITH WORK", "SQUASH HELD",
         "LANDING REFUSED", "STALLED WAIT", "ABSENT WITH MAIL", "NOT TAKEN UP")  # findings that wake the orchestrator
