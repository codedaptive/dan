# 0088: A validation run that did not finish is no finding, and a run keeps its commit

- **Date:** 2026-12-07
- **Who decided:**
  - Creator #25764, a bug stopping tessera today, inside the freeze (creator #25410 (1)). Tessera's evidence is
    #25760.
  - Orc-Codeteam-jj #25784 asked for the lines. Land builds them from SPEC v5.5 §10 as it stands.
  - The designer wrote the text.
- **What changed in the spec:**
  - SPEC v5.5 §10 step 1, new bullet "One commit per run": a run tests its one commit to its end. Nothing moves the
    validation clone during the run. A newer origin commit waits for the run to end (step 2).
  - SPEC v5.5 §10 step 4, new bullet "A run that did not finish is no finding". Only a check that ran and failed is a
    finding. A run that ended broken or capped, or with ccjin's `covered code changed during the run`:
    - files nothing for what did not finish, and is never bisected for it;
    - runs once more on the same commit;
    - if the rerun ends the same way, creator gets one NOTE.

    Such a run never counts as passed. A hang keeps its route.
- **Why:**
  - **The false findings.** Validate-run filed runs that ended broken or capped as validation failures, and bisected
    them to a squash. That opened tessera's false fix-forwards validation#31 and #32, and two coordinators spent
    turns on them. The 694a388da run ended `full-suite command broken covered code changed during the run`, and no
    check had failed (`~/land-check-logs/694a388da9e46e25159843cf5750a5e776902f3e.log`).
  - **The moving clone.** Tessera's develop moved the validation clone to 7b032cbf1 at 12:31, during the 694a388da
    run (creator #25764 (2)). A move like that changes covered code under a run that is still going.
  - **No weaker check.** Step 4 already said "only a real failure (step 5)" sends a fix forward. These lines say so
    for runs that never reached a failure. The run is not passed: it runs again, and creator hears when it cannot
    finish. So nothing gets through with fewer checks (creator #25410 (4)).
- **Not chosen:**
  - **Filing an unfinished run as a finding against its zone.** No zone's code failed, and a bisect of a run that
    never ended in a failure names a squash by chance.
  - **Counting a broken run as passed.** That would let a commit through G9 untested.

Later, on 12-08 (creator #27519, Coord-land #27531, order validate-run-ran-nothing): a G9 run on a ccjin team can end
with checks still unproven, and nothing said what G9 records then; the retry rule covered only error and toolchain
results. §10 step 4 gained the bullet "A check left unproven": such a run has not finished for those checks, so it
takes this ADR's route. It records `unproven` naming them, neither a pass nor a failure, files nothing, runs once more
on the same commit, and on a second unproven ending creator gets the one NOTE and the commit is not due again until
origin moves. A level with no checks listed is not unproven. Coord-land picked the result and the retry; the NOTE
after the rerun is this ADR's existing rule. That is my reading.

The same day (Coord-land #27650): when G9's `ccjin status` read after the runs cannot be read, or reports a problem,
no check's verdict is known, so nothing can be named unproven. The run records `error`, as the same read before the
runs does, and is tried again as a run that could not run; the receipts its runs made are kept, so the retry is
answered from them where they hold. §10 step 4's bullet says so.
