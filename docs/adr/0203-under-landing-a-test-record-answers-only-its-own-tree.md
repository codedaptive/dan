# 0203: under landing, a test record answers only its own whole tree

- **Date:** 2026-12-23
- **Status:** accepted
- **Who decided:**
  - Orc-Dan ordered the change (#46194, severity 1);
  - Coord-zonetool built it (order record-answers-own-tree) and asked for these lines (#46254);
  - the designer wrote the spec lines.

## What changed in the spec

`zone/docs/SPEC.md`, `zone-tool test`, the `--scope DIR` rule: under landing (`CODETEAM_LANDING=1`), a test record
answers only a run on its own whole tree. There is no scope answer, no widened-scope answer and no restamp. Outside
landing, the scope rule stands as written.

## Why

- **The scope rule.** It lets a record stand until something DIR's tests can touch changes. That suits a lead proving
  its own folder, but not a landing.
- **The base rerun.** Land reruns a failing check on the base to learn whether the batch caused the failure. The batch
  tree and the base often hold the same files under DIR. So the batch tree's record answered the base run, and the
  base was never tested.
- **The effect.** A failure then reads as "fails on the base too", and the batch is let through, or the wrong zone is
  blamed. That is a wrong landing verdict, which is why this is severity 1.
- **Under landing, the tree is the question.** Every landing run asks about one exact tree, so only that tree's
  record can answer it.

## Options not taken

- **Keying base reruns apart by a salt.** Each caller would have to remember it, and any landing run without the salt
  would keep the hole.
- **Dropping scope answers everywhere.** Leads would lose a real saving on unchanged folders, and outside landing the
  rule is sound.
