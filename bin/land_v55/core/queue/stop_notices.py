# stop_notices: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

# What Stage 2 prints for each infrastructure stop, after the steps it names (stage2_steps, D402 and D406).
STOP_NOTICES = {
    "disk": ("DISK: {steps} stopped on a full disk (No space left on device): the machine, not the work order, and "
             "not a test failure. Nothing was queued and there is nothing to fix or check by hand: the tools measure "
             "space and clear idle build output themselves. Run land again (Time Machine's hourly snapshot holds "
             "deleted files from :00 until its backup ends); if it fails the same way twice, tell your "
             "orchestrator."),
    "cache": ("CACHE: {steps} stopped on an error in the machine's shared Swift compile cache: "
              "the machine, not the work order, and not a test failure. Nothing was queued and there is nothing to "
              "fix. Run land again; if it fails the same way twice, tell your orchestrator."),
}
