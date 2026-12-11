# 0032: A refused or failed launchd install

- **Date:** 2026-12-01
- **Who decided:** Designer-CodeteamJJ, on Orc-Codeteam-jj's request (#22283), from buildq's member of set
  `launchd-label-neutral` (buildq #22280) and Kong's review of it.
- **What changed in the spec:** SPEC-launchd-labels §3.2 gains three points:
  - an install runs its check that the old job is gone before it boots out any job, so a refused install leaves
    the job that was running loaded;
  - an install that is refused, or whose load of the new job fails, leaves no new plist installed, and exits
    non-zero naming why;
  - a load that fails comes after the bootouts, so the job it was to replace is no longer running then.
- **Why:**
  - §3.2 said a refused install does not install the new job, but not what a refusal leaves running or what a failed
    load leaves behind.
  - Buildq's lead built `codeteam-watchdog install` to remove its new `com.codeteam.` plist and exit 1 on either
    failure. A plist left in place would load at login as a job that was never checked.
  - Kong found that shared's reinstall (`reinstall` in `share/codeteam_launchd_reinstall.py`) boots out the running job before its
    check can refuse, so a refusal left the buildq watchdog stopped. A refusal that stops the running job breaks §3.1's
    aim as surely as two copies would. Orc has ordered shared to run the check first (#22282).
- **Not chosen:** reloading the replaced job after a failed load. The spec has never asked for it, so the line states
  what is left running and asks nothing more.
- **What it replaces:** nothing. The spec said nothing about either case.
