# 2030: a publish's zone move records a moved folder's start again

- **Status:** accepted. Land's docs-boundary-fix builds it (1f0b75ac5, 8c836d7c4, 962c2a7e9).
- **Date:** 2026-12-24
- **Who decided:** the designer, on land #5774 and Orc #5777, from creator #5619 and #5620.

## What changed in the spec

- **SPEC v5.5 §4 step 4 (G2), "The range starts at the request's own start."** A publish's zone moves become a writer of
  a request record's `zone_boundary`, beside the cut, each join and a hotfix's move. Once the moves end, a failed one
  included, each live record of a moved zone, a held one too, takes its folder's base from `ccwuji status` when:
  - the status is not a paused replay;
  - that base differs from the recorded start;
  - it is an ancestor of both the folder's last commit and `zone/<zone>`.

  Otherwise the start is unchanged. The record's `base` is not changed.

## Why

- **The start went stale at a publish.** docs-follow-kzzyyomp recorded `d5d3f1de5`. Then ccwuji's after-publish step
  replayed its folder onto seven orc spec commits and hooks' `f287f3d9a`. No land writer ran on that path. So the
  docs pass's subject check over `d5d3f1de5..fa3c78cfe` saw eight commits that were not the request's, and refused.
- **Only a real move counts.** Wuji's folder base is the one source that says where the folder sits. Taking it only
  when it is an ancestor of both the folder and the zone means that a zone moving alone never advances the start. It
  also means that a failed or paused replay never hides the request's own commits.

## Option not taken

- **Re-derive the start at each reader** (docs-land, absorb, widen). Every reader would repeat the same walk, and
  they could disagree. One writer at the move keeps the record true for all of them.
