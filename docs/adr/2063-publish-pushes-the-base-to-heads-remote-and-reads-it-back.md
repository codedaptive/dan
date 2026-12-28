# 2063: Publish pushes the base to heads_remote and reads it back

Date: 2026-12-27. Decided by: creator #15256 (operational replacement readiness), carried by Orc #15259; recorded by
the designer. Land builds it as land-publish-heads-remote.

## What changed

SPEC v5.5 G8 gains a step after `ccwuji publish`: push the landed base commit to `heads_remote`, then compare the
remote's hash with it.
- A failure is shown and retried without retesting.
- `integration` is never pushed to GitHub.
- A zone push is read back before its folder is cleaned up.
- Wuji's origin is unchanged.

## Why

The base on GitHub is what other people use. A publish that moved only the local base, or a push that never
arrived, went unseen. The readback proves the copy, and retrying without a retest keeps a network fault from costing
a test run.
