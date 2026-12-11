# 0139: Jin decides which tests run

- **Status:** accepted, not built
- **Date:** 2026-12-11
- **Who decided:** Bob, through creator #31538 (required, ahead of everything): "a test can only run if it can be
  proved to be required; Jin will not run a test that is not needed; we have to use it correctly."
- **What changed in the spec:** SPEC v5.5:
  - **§1 principle 8, new.** Every test the pipeline runs goes through `ccjin run`: G1, G4, the landing's runs, G9,
    zone-check's test part and `make accept`. No step calls a test runner directly. Every gate accepts ccjin's verdict
    as it stands, and none keys a test result on a commit or a whole tree. A unit group that takes integration time
    is misfiled, and its slow tests move to the integration group.
  - **§1 principle 7.** A test result carries when its covered inputs did not change, answered by ccjin. The
    byte-identical rule now covers only the Tao check's record.
  - **§5 step 2.** After a join's rebase, the request's checks stand when `ccjin status` says `proven` for them on the
    rebased code. The rule that G1 must be fresh on the exact commit, and its byte-identical test, are gone.
- **Why:** ccjin already knows which covered inputs a rebase or a move changed. A gate that keys on the commit runs
  again tests whose inputs did not change.
- **For the build (creator's items 3 and 4):**
  - Every direct call of a test runner in land, zonetool, runtime and the launch scripts is routed through ccjin, and
    the list of what changed goes to creator.
  - Runtime's 22-minute unit group is split, and its integration-speed tests move to the integration group.
- **Not settled:** a team that has no ccjin set up has no way to run a test under principle 8. Whether such a team
  gets ccjin as setup first, or keeps its own runner until then, is creator's to settle with Bob.
