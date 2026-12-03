# 0071: A helper Claude Code closed after its last answer has handed back

- **Date:** 2026-12-03
- **Who decided:** Loop found the fault (#24495), from runtime #24493. Orc-Codeteam-jj confirmed loop's fix
  (#24505). The designer wrote the line and widened it to a helper of its own (#24507).
- **What changed in the spec:** SPEC-api-retry-wait §4.4.
  - **Handed back** now has two cases for a last answer that ends its turn: nothing it started is still running, as
    before, or Claude Code has closed it since (`"finished": true`), whatever it left running.
  - **Blocked** now needs that Claude Code has not closed it.
  - **Dead's** `"finished": true` record now applies only to a helper closed with no last answer that ends its turn.
  - §6 gets a row for the closed-after-answer case, and §7 a not-chosen item.
- **Why:**
  - **The fault.** A helper that leaves a background command with no notification, as an auto-backgrounded Bash
    does, counted as still running after its last answer. Once Claude Code closed it, `"finished": true` made it
    dead. From loop's 046e5653 on, the dead NOTE named three of runtime's finished helpers dead, one of them under a
    live lead. Acting on it restarts published work or stops a live lead.
  - **Closed after its answer, it has returned.** Claude Code closes a helper once it has given its session its
    answer. Whatever it left running is no longer its work in progress.
  - **A helper of its own too.** Loop's fix named only a background command. A helper of its own that is still
    running would make the same false "dead" through the same path, and that child is judged by its own records. So
    the closed test comes before the check for running work.
- **Not chosen:**
  - **Waiting for the background work's notification.** None may ever come, so the helper would stay running and
    then turn dead.
