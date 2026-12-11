# 0016: The loop answers a permission question No after 2 minutes

- **Date:** 2026-11-30
- **Who decided:** Bob, approved and required, through creator #21535 (2026-11-30 08:23). Orc-Codeteam-jj asked for
  this record (#21537). Written by Designer-CodeteamJJ.
- **What changed in the spec:** a new file, `docs/design/SPEC-permission-prompt-2026-11-30.md`. When a session's
  pane shows a Claude Code permission question, the loop:
  - shows the session as `permission prompt` in status;
  - answers No after 2 minutes, never Yes;
  - sends the session one line telling it to put the steps in a script file;
  - tells the orchestrator which session and which command.
- **Why:**
  - Moot's Coord-tooling sat 11 h at such a question, and it recurs.
  - Status showed such a session as `TYPING (mail held)`, not as waiting on a question.
  - No fails only the one command, and the agent redoes the step safely. Yes could run an `rm` nobody checked.
- **Where it lives:** in its own spec, not in SPEC-gortex-additions, because it does not come from the Gortex review.
  It does not belong to milestone 17's done condition either. It uses the pane check in that file's item 3, in the
  way every key and message the loop types does.
- **What it replaces:** nothing. Before this, the loop left the question standing.
