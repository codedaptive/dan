# 0145: zone and request folders copy the team checkout's whole Ting index

- **Status:** accepted, not built (land's seed-folder-ting builds it, not on main yet)
- **Date:** 2026-12-11
- **Who decided:** Bob's throughput pass, through creator #32170 (Orc-Ting #32163, Ting's spec rule 11): zone folders
  get their Ting index by copying the team checkout's whole `.ccting` index. The designer settled Kong's sev 1 on
  land's seed-folder-ting (land #32315, Orc-Dan #32317) from that, with no new question for Bob.

## What changed in the spec
- **SPEC v5.5, the order each ZWT and RWT is made in:** its Ting index seed, in place of the CodeGraph seed.
- **SPEC v5.5 §14 item 3:**
  - a folder with no `.ccting/ccting.db` gets the team checkout's whole Ting index by an SQLite backup copy;
  - `ccting init` runs only when the team checkout has no index;
  - a failed copy leaves the folder unseeded and starts no init;
  - the copy may cover paths outside the folder's sparse set, and that is allowed;
  - the CodeGraph server spec's rules 3 and 11 stay as history.

## Why
- **Cost.** A copy takes about 0.1 s. A `ccting init` takes 5 to 10 minutes: on 12-11 there were 21 inits and
  2616 s spent on them.
- **No loss.** A wider index answers no worse in a sparse folder.
- **The old rulings were about other tools.** The sparse-index rule and Bob's 11-19 ruling (Q-rwt-seed-scope: whole
  copies "stop happening once Tessera lands") were written for CodeGraph and Tessera. CodeGraph left every team on
  12-10, and Tessera did not become the index. Ting copies a sibling worktree's whole index by its own design. Bob's
  later throughput pass asks for exactly that.
