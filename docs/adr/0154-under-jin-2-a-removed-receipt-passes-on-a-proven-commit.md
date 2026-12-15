# 0154: under Jin 2.0, a removed receipt passes on a proven commit

- **Status:** accepted, built on zone/shared (`dan.jin.removed_passing`; the request jin-crossing-proven, `ea21c12f0`).
  It takes effect when Jin 2.0 goes live for Dan at J7.
- **Date:** 2026-12-14
- **Who decided:** Bob approved SPEC-jin-2.0 on 2026-12-13 (draft 25). Under it Jin keeps no receipt files in the
  tree (§14: "After recording, `validation/jin/`, every `.jin/` folder and land's receipts commits are deleted"), and
  `proven` is the only check a gate makes on a commit (§12). Shared's lead chose the wording below in a `Chose:` line.
  Kong raised it (shared #34458), and Orc-Dan asked for the spec line (#34461). The designer folds it in here.

## What changed in the spec
- **SPEC v5.5 §18 item 3, the "Check receipts" bullet:**
  - No file a request adds or changes under `validation/jin/` or `.jin/` passes G1. Each fails like any file outside
    the walls.
  - A file the request removes under `validation/jin/` passes when it has a receipt's path shape, and
    `ccjin proven HEAD` in the request's folder exits 0.
  - Any other exit, or no ccjin found, passes no removal.
- These Jin 1 rules are gone:
  - an added receipt passed when ccjin accepted its signature;
  - a removal passed when the request's commit still held a receipt of the same check (land #27944, Kong #31809).
- The plan-check part of the bullet is unchanged.

## Why
- SPEC-jin-2.0 has no receipt and no status for one check (§13 removes `status` and `checks`). So the walls cannot ask
  whether "a receipt of the same check" is still there. The one question Jin 2.0 answers about a commit is `proven`.
- After recording, every repository deletes its `validation/jin/`. A request that removes those files should pass
  where its own commit is proven, and fail where it is not.
- Jin 2.0 writes nothing into the tree. So an added or changed file there was not written by Jin, and the walls refuse
  it like any other.

## Left to others
- **The receipt regex lives twice:** in `dan.jin.removed_passing` and in land's `crossing.py`. Shared's `Chose:` line
  says a later fix-forward removes the second copy (house-design rule 1). That is found work for Orc-Dan.
- **The other receipt lines in SPEC v5.5:** §1 principle 8 and §5 step 2 still speak of a check's receipt standing.
  They move to `ccjin prove` and `proven` with the gate lines, when Jin 2.0 is live.
