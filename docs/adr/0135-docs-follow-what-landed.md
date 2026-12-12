# 0135: docs follow what landed, written by one docs seat per repository

- **Status:** accepted, not built
- **Date:** 2026-12-11
- **Who decided:** Bob, through creator #31380 (required, highest priority): "docs chase reality and don't block
  progress", and "any re-test or re-check must defend that it prevents an unrecoverable error".
- **What changed in the spec:** SPEC v5.5:
  - **§26, new.** It covers:
    - the docs queue: one job per published squash, in landing order;
    - the docs seat: first come, first served, coalescing consecutive jobs on the same files, and updating the
      SPEC, INTERFACE and README files and the examples from the diff and the request orders;
    - the commit message `docs: follow squash <id> (request <name>)`;
    - the model: `claude-haiku-5-5` by default, `[land] docs_model` per repository. The default was first
      written as `claude-haiku-4-5`. It changed before the build because Haiku 5.5 is the fleet's Haiku (creator
      #31690, Orc-Dan #31693, 2026-12-11);
    - docs commits that land with the tool's approval and no review;
    - ADRs written `accepted, not built`, which the docs job marks built and writes into the SPEC;
    - one finding for the designer on behaviour no ADR covers;
    - `[land] docs_hold` (`never`, `promote`, `publish`);
    - the zone guard's refusal of `SPEC*` and `INTERFACE*` writes in request folders;
    - no comment finding sending work back at any gate.
  - **§4 steps 6 and 7.** The coordinator's docs pass no longer covers the SPEC, INTERFACE and README files and the
    examples. A lane's SPEC no longer rides with its code.
  - **§23 step 2.** The docs seat writes the spec files and the ADRs' status lines.
- **Why:** docs written before the squash lands are written from intent, and they held squashes for wording. Written
  after the squash lands, from its diff, they describe what is true, and nothing waits for them unless the team sets a
  hold at promote or publish.
- **Items in the same request already in the spec:** creator #31380 item 5 (a) and (b) are ADR 0134 (§7 step 4, §6
  step 5 and §8).
- **For creator's catalog side:**
  - The docs agent file and its front matter.
  - The comments rule.
  - The product rule that an ADR is never built from ("The spec, and ADRs" in `rules/product.md`). It now
    contradicts §26 step 4, where a pending ADR is a work order.
- **Added 2026-12-12** (Orc-Dan #32779, runtime #32778). §26 step 2 gave a coalesced job's commit message "one line
  per squash", but `ccwuji save` takes one sentence and refuses a line break, so the docs seat's save was refused
  twice (#32479, #32649). The message is now one line, naming each squash in the same form, separated by semicolons.
