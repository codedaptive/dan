# 2047: a closed docs folder goes once its work is on the remote

- **Status:** accepted; the branch-deletion step was superseded by squash `lxmnxolkzxkwolrusoxtwtvktotkzquy`, which leaves the branch for ccwuji's drop.
- **Date:** 2026-12-25
- **Who decided:** creator ordered closed docs folders cleaned up (#9446). Land built it in ff-docs-done-cleanup
  (cfe1cfc31), and Kong asked for the ADR (Orc #9547). The designer wrote it into the spec.

## What changed in the spec

- **SPEC v5.5 §26 step 3** gains "A closed job's folder goes once its work is on the remote". Each `docs-done`, and
  the publish of a direct docs follow-up, removes every closed docs job's folder once three things hold: zone/orc's
  newest passing ZIT holds the docs commit, that tested commit is pushed and read back (§30 step 2), and the folder has
  no uncommitted change. The removal follows §30 step 3: unique work checkpointed, the folder cleaned and removed, the
  request branch deleted when the tested commit holds its tip, then the record retired. A folder that fails any of
  these stays with one kept line and is tried again at the next `docs-done`.

## Why

- A docs job lands through `docs-land` and never through a zone squash, so §30's end of a request, which runs at a
  zone landing, never reached its folder. Closed docs folders piled up on disk (Orc's patrol, #2346 and #2368).
- §30 already says when any request's work is safe to drop: when the remote holds the tested commit and reads it back.
  Docs folders take the same rule rather than a second one.
- `docs-done` is the moment the seat says it is finished, so it is the natural time to sweep. A folder not yet safe
  waits for the next one, and §28's gate sees it in the meantime.
- Deleting the branch before retiring the record means a failed delete leaves the record live, so its kept line stays
  true.

## Options not taken

- **Remove the folder at `docs-done` itself.** The docs commit may not have passed a ZIT or reached the remote yet, and
  §30 forbids dropping a request's only copy.
- **A sweep of its own on a timer.** `docs-done` already comes after every job, so a timer would add a second trigger
  with nothing to add.
