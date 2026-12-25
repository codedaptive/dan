# 2048: a G7 selected-nothing failure goes to the base run

- **Status:** accepted.
- **Date:** 2026-12-25
- **Who decided:** the designer, on land's g7-selected-nothing (c5825cc19, the port of Dan 1.x ADR 0264 amendments 1
  and 2) as Orc #9898 brought it. Land, its reviewer and Kong's check recommended the other option (below).

## What changed in the spec

- **SPEC v5.5 §11, "A G7 failure traced to no squash",** gains "A selected-nothing failure goes to the base run too".
  - A reached zone that G7 fails for selecting nothing (no step built, or every step `NO TESTS`, while it holds a
    test file of the kind asked) is traced to no squash.
  - Its failing check on the base is the zone's G7 selection, planned from the same reach and run on the base commit.
  - The base selects tests and they pass: item 2 finds the squash that caused the empty selection.
  - The base selects nothing too: item 1 records `g7-no-new-failure`, the batch publishes, and a fix order goes to
    the zone that owns the unselected tests.
  - It is never judged on the tip alone.

## Why

- **The rule can stop a landing as written.** Land's case was that a `NO TESTS` or no-step failure always fails on the
  base too, so item 1 would always excuse it. That holds only for a gap that was there before the batch. When a squash
  moves a test out of its root, or changes a selector or a manifest, the base still selects and passes, and item 2
  sends that squash back. That is the failure the selected-nothing rule exists to catch in a batch.
- **A gap the batch did not make is not the batch's failure.** §11 item 1 (Bob, creator #26182) publishes a batch
  that adds no failure, and Bob's METHOD-no-false-stops lets only a failing test or a failing build stop work. Judging
  on the tip alone would let one lane's standing gap, such as tests a planner cannot reach, stop every batch that
  reaches that lane until someone fixes it.
- **Nothing passes silently.** Dan 1.x ADR 0264 was written because G7 passed a lane it never tested. Here the gap is
  recorded as `g7-no-new-failure` with a fix order to the owning zone, so it is seen and owned. It never counts as a
  pass.

## Option not taken

- **Judge a selected-nothing failure on the tip alone, never excused by a base failure** (land's, its reviewer's and
  Kong's recommendation). It narrows Bob's §11 rule, and turns a standing planning gap into a stop for every batch
  that reaches the zone. It would also need Bob's go-ahead, since §11 item 1 is his text.
