# 0162: promote counts the next numbers on from candidate's unpublished pre-release

- **Status:** accepted. Land built it in promote-publish-v55.
- **Date:** 2026-12-17
- **Who decided:** land, with Kong, chose it while building promote-publish-v55. The designer confirmed it from the
  documents (SPEC v5.5 §12 step 8, global rule 17), answering land #35461 (#35463).

## What changed in the spec
- **SPEC v5.5 §12 step 8, a new bullet, "The base":** the base is the higher of two versions: the last release, and
  the unpublished pre-release on `candidate` when there is one.
- **`promote`** allows only the next numbers after the base. It names the base and those numbers, and names the
  pre-release's tag when the pre-release is the base. Its refusal of the version the pre-release already carries
  (ADR 0159) is now the case where the pre-release is the base.
- **The number follows what `<commit>` carries past the base's commit,** which is `main`, or `candidate` when its
  pre-release is the base. Before, it followed what `main..<commit>` carried.
- **§14 item 4** says the orc zone counts on from the pre-release.

## Why
- ADR 0159 made `promote` refuse the version an unpublished pre-release on `candidate` already carries. It left open
  which numbers are allowed after that refusal. As written, they still counted from the last release.
- **Counting from the last release breaks rule 17 for fixes.** Take `v1.2.0` released and `v1.2.1` unpublished on
  `candidate`, and a follow-up that carries only fixes:
  - the allowed numbers were `1.2.1` and `1.3.0`;
  - `1.2.1` is refused as carried;
  - so the follow-up had to take `1.3.0`, a feature number, against rule 17.

  Counted from the pre-release, it takes `1.2.2`.
- **Counting from the last release can also go backwards.** With `v1.3.0` unpublished on `candidate`, `1.2.1`
  passed. That is a number below a tag already built, on a commit that carries the pre-release's feature.
- **A built pre-release tag is a number already spent.** §12 step 8 refuses the carried version "so no tag is built
  twice", and counting on from it keeps the tags rising.
