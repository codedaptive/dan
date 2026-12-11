# 0134: a second run defends itself; identical patches carry their approval; a squash that crosses no zone lands at once

- **Date:** 2026-12-11
- **Who decided:** Bob, through creator #31314 (required): "Any re-test or re-check must defend that it prevents an
  unrecoverable error." He called the repeat checks bad design and very discouraging. Items (2) and (3) of the same
  message are his, ahead of the full list.
- **What changed in the spec:** SPEC v5.5:
  - **§1 principle 7.** Bob's sentence, quoted. A second run over work already checked happens only where the spec
    names the unrecoverable error it prevents, and only in the case where that error can happen. Every other second
    run is answered from the first run's record by the landing tool, with no message, no model turn and no wait. An
    approval carries to a commit whose own patch is byte-identical. A G1, G4 or Tao-check record carries when its
    inputs did not change.
  - **§6 step 5.** G4 after a zone moves onto a new origin runs only the checks whose inputs the move changed. A move
    that changed nothing in the zone's reach leaves the record standing. The step's "Stage 8" is corrected to Stage 6.
  - **§7 step 4.** The approval carries to any new commit whose own patch is byte-identical to the approved one: a
    publish's move, a hotfix's move, or a re-squash that took in nothing new. The patch is compared as Kong's fold
    compares it, and the commit message is no part of it. The landing tool re-records the approval itself: no message
    to Kong, no model turn, no wait.
  - **§8.** A comment-only squash, or one whose reach names no kit outside its own zone, lands as soon as it is
    approved. Only a squash whose reach crosses zones may wait for another about to be approved.
- **Why:** each second run costs a model turn, a test run or a wait. Before this change the spec did not ask whether
  the second run could catch anything the first had not. The batch wait in rule 13 exists to share one integration run
  across zones. A squash with no reach outside its zone shares nothing.
- **Still open:** creator's item (1). The list of every second run in the v5.5 flow, each with the unrecoverable error
  it prevents, goes to Bob through creator before the code batch. A second run that names no such error is removed
  from the spec in the same batch, once Bob has the list.
