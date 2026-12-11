# 0142: the docs seat runs on GPT-6.1 Terra, and GPT-6.1 Sol reviews it as a trial

- **Status:** accepted, not built
- **Date:** 2026-12-11
- **Who decided:** Bob, through creator #31867: "the docs seat runs on GPT-6.1 Terra, reviewed by GPT-6.1 Sol until we
  are sure Terra does good work". The reason: there is more Codex quota than Claude quota right now.
- **Already done on creator's side:**
  - catalog `1c039da5`: the agent `docs` is on `gpt-6.1-terra` (medium), and a new agent `docs-review` is on
    `gpt-6.1-sol` (medium);
  - Dan's live manifest sets `[land] docs_model = "gpt-6.1-terra"` (hotfix 20261211-133111).
- **Order:** it is built with the docs pipeline (ADR 0135).

## What changed in the spec
SPEC v5.5 §26:
- **Step 2, "Its model."** On our teams, the docs seat runs on `gpt-6.1-terra`. The shipped bundle's default stays
  `claude-haiku-5-5`, because §24 step 1 ships Claude models only.
- **Step 8, new: `[land] docs_review`.** It is `false` by default, and creator turns it on for every team for now.
  - After each docs commit lands, the loop starts the `docs-review` agent on it.
  - Its report's last line is `GOOD` or `FIX`.
  - A FIX report becomes the docs seat's next job. The commit that job makes is not reviewed again.
  - The review holds nothing: no landing, promote or publish waits for it, and `docs_hold` does not wait for a FIX
    job.
  - Each review is one row in `<team root>/land/docs-review.jsonl`, and the landing tool prints each team's `GOOD` and
    `FIX` totals.
- **Step 9:** the old step 8, "Done when", now also covers step 8.

## Why
- **The review is Bob's trial of the model,** not part of the pipeline. It goes when Bob says Terra is proven, by
  setting `docs_review = false` everywhere. Rule 10 does not bar it: it is the only review a docs commit gets (§26
  step 3), and it holds no work.
- **The count** is how creator shows Bob Terra's record.

## Calls made here that Bob may revisit
- A docs commit made from a FIX report is not reviewed again. Each docs commit is measured once, and a second review
  could chase its own tail.
- A FIX job goes ahead of the queue, because creator asked for "the docs seat's next job".
- The record file and its count are the build's to name beyond `docs-review.jsonl`.
