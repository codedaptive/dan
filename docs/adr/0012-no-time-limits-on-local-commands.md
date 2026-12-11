# 0012: No time limits on local commands

- **Date:** 2026-11-28 (order); written 2026-11-29.
- **Who decided:** Bob, through creator #20888 item 2 (general.log 2026-11-28 21:42). Orc-Codeteam-jj ordered it to
  every zone as set no-timeouts (#20892-99) and asked for this record (#21170). Written by Designer-CodeteamJJ.
- **What changed in the spec:** a new file, `docs/design/SPEC-time-limits-2026-11-28.md`:
  - jj, git, make, cargo, test runs, folder-widen and the other local programs the tools run have no time limit;
  - tests carry no deadline of their own;
  - only calls to a server or the network that are known to hang keep a limit, and each is listed for creator;
  - a stop on a silent and idle run, and a wait that ends only the waiting, are not time limits on a command;
  - folder-widen runs only when the request folder is missing paths.
- **Why:**
  - Bob asked why reliable foreground commands carry time limits.
  - The tools carried 68 explicit timeouts, 13 of them 60 s.
  - Folder-widen's 60 s kill (`share/codeteam_jj_widen_request.py:10`) cancelled work, left a git `index.lock` and
    broke the folder.
  - Folder-widen ran on every test call, not only when paths were missing.
- **How the line between a limit and a wait was drawn:** Orc-Codeteam-jj's calls while the set was ordered: the
  silent-and-idle hang watches (#20905, #20916), bounded waits that hand back a ticket (#20916), and waits on other
  processes, kill escalation and retry budgets, which stop no work (#20926, #20973).
- **What it replaces:**
  - the 20 s bound on launchd's bootout wait, recorded only in frozen `v2/DECISIONS.md` (D328, D330);
  - `step_timeout_s` and `tests_timeout_s` in SPEC-branch-flow-v5.1.
