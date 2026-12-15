# 0150: the docs_review seat key, seat_is_set, and a join with nothing to join

- **Status:** accepted. Built in shared's squash `eb312afae` (rvpowvnw), approved and not landed yet. Land's reading
  of `not-joined` (set-path-fixes) is not built yet; until it is, land reads it as a conflict and keeps the folder.
- **Date:** 2026-12-12
- **Who decided:** shared built it (seat-docs-review-key, Orc #32768; seat-is-set, Orc #33087;
  join-no-commits-not-joined). Kong found no spec line for it in his review of the squash (#33405). The designer
  records it here (Orc-Dan #33407).

## What changed in the spec
- **SPEC v5.5 §24.3, the `[seats]` table:** a `docs_review` row, default `"docs-review"`, for the docs-review agent of
  the docs model's trial (§26 step 8). The loop already starts that agent under this name.
- **SPEC v5.5 §24.3, "One function":** the same module answers whether a manifest sets a seat's name itself
  (`seat_is_set`). It returns no name and has the same keys as the table, so the one-function rule covers it.
- **SPEC v5.5 §5 step 3, "Nothing to join":** a request with no commits of its own is not joined. The join answers
  `not-joined`, the zone stays where it is, and the folder and its branch are kept.

## Why
- **`docs_review`.** §26 step 8 starts a docs-review agent. Its name was a default inside the loop, and the table
  listed eight keys while the code read nine.
- **`seat_is_set`.** codeteam2 finds a peer team by its orchestrator's name. Every team left to the default is called
  `"Orchestrator"`, so a mail to `"Orchestrator"` would match them all. Only a team that sets the name itself is
  found that way. That test needs to know whether the name was set, which `seat_name` alone cannot tell.
- **`not-joined`.** Before this, `ccwuji join` answered `joined` for a request with nothing saved (its `from` equal
  to its `to`), and the join passed that on as joined, so step 4 would remove the folder. Any edits the lead had made
  but not saved would go with it (rule 1, "never lose work"). Keeping the folder costs nothing: the lead saves and
  joins again, or gives it up with `folder-remove --drop`.

## Not changed
- Three things in the same squash are shared's own interface, not the flow. The docs seat writes them into
  `docs/interfaces/shared.md` and `zone/docs/SPEC.md` from what landed (§26, ADR 0144):
  - the `stderr` key on a ccwuji answer, and the stderr suffix on a refusal;
  - the `not-joined` value of `JoinResult` as a return value;
  - `run_planned`'s cargo kind, with `cargo_test_command`.
- The cargo kind keeps §1's "through ccjin only": `run_planned` runs as a ccjin check (`jin.toml`), so its cargo leg
  is a step inside that check, not a test runner called directly.
