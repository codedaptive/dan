# 0165: tool-check judges the request's own tree when its base does not build

- **Status:** accepted, built in zone land (tool-check-own-tree: 264961a4a, f0a5aac0b, 5bbaf85eb), not yet published.
- **Date:** 2026-12-17
- **Who decided:** the designer, answering Coord-land #35722 (ANSWER #35723). The work is Wuji-Creator's ask #35533
  item 3, put on Dan's queue by creator #35553 item 7.

## What changed in the spec
- **§4 step 1, G3, "The Tao check comes first."** When `cctao` exits 5 because it could not run a rule on the
  request's base, as when the base does not build, tool-check runs `cctao` once more with `--added-lines`. That run
  still builds and checks the request's own tree, and judges the lines the request adds. Its exit stands, and the
  record names the mode that judged it (own-tree).

## Why
- **The join guards the request's lines, not its base.** G3 already takes a check that has seen every line the join
  guards: a covering path run is enough though a rule that reads across files sees only its paths. A run that judges
  the request's added lines on its own built tree has seen those lines too.
- **A broken base refused even a clean backout.** Wuji's zone/cli base could not compile, so `cctao`'s run on the
  base exited 5 and tool-check refused even cli's clean backout (Wuji-Creator #35533).
- **Nothing the request adds goes unchecked.** The retry builds and checks the head, so a request whose own tree does
  not build or carries a quality error is still refused (exit 5 or 1).
- **Not Bob's.** G3 still passes only on tool-check's exit 0 from a real check of the request's lines. This reads the
  existing gate for a case it did not name; it adds no stage and drops no check.

## Not changed here
- **zone/docs/SPEC.md** (tool-check's exits, and zone-tool's reading of exit 5) is the docs seat's after land's squash
  lands (§26 step 6), from land's hand-back wording.
