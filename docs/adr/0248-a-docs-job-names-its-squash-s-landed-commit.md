# 0248: A docs job names its squash's landed commit

- **Status:** accepted. Built in land ff-docs-job-commit (12ac67bac, 26c5dcea0).
- **Date:** 2026-12-24
- **Who decided:** the designer, on land's fix-forward via Orc-Dan #50589.

## What changed in the spec

SPEC v5.5 §26 step 1: a docs job's commit is its squash's own landed commit, the `landed` of its published row. That
is the squash's land merge on integration, or the squash itself when it fast-forwarded, or the hotfix commit. It is
never the publish target the members of a batch share. The docs seat reads `<commit>^1..<commit>`. A single publish's
landed commit is its target.

## Why

- **The target is the whole batch.** Every member of a batch publish shares one target, so a job that named it gave
  the docs seat the whole batch's diff for each squash. The landed commit's diff against its first parent is that
  squash alone.
- **It matches `show`.** §26 step 1 already has `codeteam-land show` print the row's `landed` commit for the same
  reason (ADR 0233). The docs job now reads the same field.
- **The code already does this.** `queue_docs_job` queues `row.get('landed', target)`, so only the text changes.
