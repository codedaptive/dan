# 0148: the deck runs one targeted lsof per ps pass, to match work by working directory

- **Status:** accepted. Built on zone/deck in squash kzpznmun (`2ceafcb6b`), which is not landed yet.
- **Date:** 2026-12-12
- **Who decided:**
  - Creator #32387, a fix-forward. Its fix named "one 'lsof -d cwd -Fpn' per collect, or proc_pidinfo".
  - Orc-Dan ordered it as deck-stall-by-cwd (#32389).
  - The lead chose `lsof -Fpfn` on the work tools' pids, with a 5 s bound. Its `Chose:` line (`bb18e97a6`) gives the
    reason: one call returns both the working directory and the open zit lock files.
  - Kong reviewed it. The designer records it here (Orc-Dan #32556).

## What changed in the spec
- **The deck's SPEC, interface section** (`v2/codeteam2/deck/SPEC.md`). It said the deck "runs no `lsof`". Now:
  - each `ps` pass runs one `lsof`, and only on the pids of work tools;
  - the deck uses it to match a tool to a worktree by working directory, and to see a join holding a zit lock file
    open.
- **The work tools.** ccjin, ccwuji, ccting, cctao, codeteam-land, git and pytest count as work, beside the build
  tools.
- **A new state.** A silent agent whose join holds a zit lock open shows as `waiting on zone/<z>`, not as stalled.
- **What the deck SPEC gains** (Orc-Dan #32567). Besides the `lsof` line:
  - `builds.zit_waits`;
  - the agent flag `waiting_on_lock`, shown as `waiting on zone/<z>`.
- **Who writes the text.** The docs seat writes all of this into the deck SPEC when the squash lands (SPEC v5.5 §26,
  ADR 0144), as the squash's own message says. SPEC v5.5 itself does not change.
- **What this supersedes.** It supersedes the no-`lsof` choice in frozen `v2/DECISIONS.md:828`: decision 111's "Not
  taken: … (b) lsof (S-15, and the budget)". Decision 111 was about the warm lock. Its other parts stand, and the
  deck still tests no flock. `v2/DECISIONS.md` is frozen history and is not edited.

## Why
- **Working agents were shown as stalled.** At 23:50 on 12-11 the deck showed 18 agents stalled, and 16 of them were
  working.
- **Arguments alone cannot place a tool.** Leads run `ccjin run …` from inside their request folder, so the folder
  is not in the arguments, and ccjin was not counted as work. A lead waiting 15 to 40 minutes on a test run read as
  stalled.
- **Only the working directory places it**, and getting the working directory means one `lsof` or `proc_pidinfo`
  call.
- **The cost stays small.** The call is limited to the tool pids and bounded at 5 s, so the deck's "one broken
  source never stops a refresh" still holds.
