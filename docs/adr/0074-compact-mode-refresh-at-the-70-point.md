# 0074: In compact mode the loop refreshes a session at the 70% point, ahead of its mail

- **Date:** 2026-12-03
- **Who decided:**
  - Creator's mail watch, acting for creator while Bob is away, ordered it as required and gave two options for the
    designer to pick from (#24680 (1), from jin #24580).
  - Orc-Codeteam-jj asked for the line and recommended the first option (#24695).
  - The designer picked it and wrote the lines.
  - Loop builds the refresh and `compact-now`. Hooks builds the hook's text.
- **What changed in the spec:** SPEC-v2-idle gets a new §5, "The 70% point in compact mode", and Not chosen moves to
  §6 with three new items.
  - **§5.1.** In compact mode a session past the hook's 70% point gets the refresh as soon as it is idle with nothing
    running. There is no wait for `refresh_idle_min`, and neither `refresh_cold_min` nor `refresh_min_tokens`
    applies. Before, the refresh came only after 50 to 58 minutes idle with no mail.
  - **§5.2.** Mail waiting for the session does not stop the refresh. The refresh's commands go first, and the mail
    goes after the last command's turn.
  - **§5.3.** The hook's compact-mode text tells the session to end its turn once its step is done, and to wait for
    the loop to type the four commands. Before, it told the session to run `/refocus` and `/prepare-for-compact`
    itself.
  - **§5.4.** `compact-now` queues nothing while the loop's own refresh for that session is in progress, so a session
    compacts once.
- **Why:**
  - **The two instructions disagreed.** The hook told a session at 70% to run `/refocus` and then
    `/prepare-for-compact`. The `refocus` skill tells a codeteam session to end its turn after the report and leave
    the next command to the loop. Jin's Nagatha did what the skill says at 06:39 on 12-03.
  - **The loop's refresh never came.** In compact mode the loop typed nothing until she had been idle 50 minutes with
    no mail. A landing seat never is: she gets approvals and review requests more often than that. Two approved
    squashes sat until jin's orchestrator told her to land anyway at 07:43, and she was still at 402k tokens.
  - **Mail goes after the refresh.** Mail delivered first would start work the hook told her not to start.
  - **The double compaction already existed.** The stop hook's `compact-now` also fires on the "Ready" line that the
    loop's own `/prepare-for-compact` produces. Without §5.4 a session compacts twice, and that already happens on
    today's 50-minute refresh after the hook has fired.
- **Not chosen:**
  - **Dropping "start no new one" from Nagatha's hook text.** Her context would grow until Claude Code's own
    compaction at 100%, with no handoff, and the refresh would still not come.
  - **The same mail rule for clear mode.** No team runs clear mode, and its finish already waits on mail.
  - **Typing only the steps a session has not yet run.** The loop cannot reliably tell them, and one more `/refocus`
    costs little.
