# 0159: creator's answers on the release version, landing sets and a changed Swift test target

- **Status:** accepted, not built. Land builds the promote refusal and the set scope; zonetool builds the Swift
  target run (its earlier allow was backed out on zone/zonetool as `cb3448683`, swift-target-backout, to wait for
  this answer).
- **Date:** 2026-12-17
- **Who decided:** creator (#35335), answering the designer's REQUEST #35320. Bob, 2026-12-17, in chat with the
  designer: "questions go to the dan creator". Two other items of #35320 change global rules 11 and 16, which are
  Bob's words; creator sent those to Bob, and they are not in this ADR.

## What changed in the spec
- **SPEC v5.5 §12 step 8, "The version":**
  - The orc zone writes the version into the package file, in a normal request on `develop`, before the promote.
    The publisher cannot commit to `develop`, and `promote` only checks the number.
  - `promote` also refuses a `<commit>` whose version is the one the unpublished pre-release on `candidate` already
    carries, and names that pre-release's tag.
- **SPEC v5.5 §14 item 4, "A version promoted twice":** settled. It is refused, so no tag is built twice, and the orc
  zone moves the version first. It was open for Bob, with land deciding by a `Chose:` line meanwhile.
- **SPEC v5.5 §17, sets:**
  - Step 2: only a request the set names is cut on the merge with its partners. A member zone's other requests are
    cut on their zone alone.
  - Step 5: a member zone's squash belongs to the set only when its `Request:` lines name a work order the set names.
    A squash of a member zone that carries none of them lands alone, and the set never holds it back.
  - Step 8: the set ends once each work order it names has published, in a squash whose `Request:` line names it, or
    when the orchestrator ends it. A squash made after the naming no longer counts for a member on its own.
- **SPEC v5.5 §4 step 3, G1:** a changed Swift test under `Tests/Integration` or `Tests/Validation` runs as the one
  `.testTarget` that holds it, and no other target of that group runs.

## Why
- **Refuse, not replace.** A tag is built once, so what our machines installed and tested under a version is what
  that version is.
- **The orc zone writes the version.** Promote only checks it, and the publisher cannot commit to `develop`, so
  until now nobody's step wrote it.
- **The set scope.** At xiu on 12-12, set a21-pair (cli and refactor) held cli's unrelated approved squash while
  refactor's was unapproved (Coord-land #33488, Orc-Dan #33493). Orc-Xiu had read a set as covering only the work
  orders it names. Land and Orc-Dan recommended that reading.
- **The Swift target.** G1 already runs every test a request added or changed. Swift cannot run one test file
  alone, so a request that changed a Swift integration test could not run it before landing (moot #60476).

## Left open
- Which version numbers `promote` allows after a refused pre-release: the next numbers still count from the last
  release on `main`, so a number below the pre-release's would pass. Land decides it in a `Chose:` line, and the
  designer folds the answer in.
