# 0207: the docs-landed record names each docs commit's job and kind

- **Date:** 2026-12-23
- **Status:** accepted, built in 559ca1dba (land's docs-landed hotfix)
- **Who decided:** land built it (#46783), with Kong's check and the change review each raising severity 1 on an
  earlier heuristic. Orc-Dan asked for the spec line (#46804), and the designer wrote it.

## What changed in the spec

SPEC v5.5 §26 step 8 gains "Which commits the loop reviews". The new file is `<team root>/land/docs-landed.jsonl`,
with one row per docs commit published: `id`, `time`, `commit`, `squash`, `kind` (`docs` or `fix`) and `job`.
- **Noting.** `docs-land` notes `docs_next`'s job before `docs-done`, and the publish writes the row.
- **Reviewing.** A `fix` row is not reviewed again. A `docs` row is reviewed once. A commit with no note is `docs`
  with job `null`, so it is reviewed, never skipped.

## Why

- **The loop needed the commits.** Its docs review dispatch asked the landing tool for the docs seat's published
  commits, and the call did not exist, so the dispatch logged an `AttributeError`.
- **Step 8 needs the kind.** A FIX job's commit is not reviewed again. So the record has to say which job made each
  commit.
- **Note at `docs-land`, not guessed at publish.** The earlier heuristic read the queue at publish time. It could name
  the wrong job when the publish came after `docs-done`, or when jobs were coalesced. Noting `docs_next` at
  `docs-land` is exact, since it is the job the seat is closing.
- **Unknown means reviewed.** A commit published before this change has no note. Skipping it could hide an unreviewed
  docs commit from Bob's trial count, so it is reviewed.
- **A file of its own.** It is kept apart from `docs-queue.jsonl`, so the queue's job logic is untouched.
