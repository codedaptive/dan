# 0170: the 12-21 folds: the Jin key, base reds, backups and the floor's answers

- **Status:** accepted. Most parts are built; the fix-forwards named below are ordered by Orc-Dan.
- **Date:** 2026-12-21
- **Amended 2026-12-23** (runtime #44528, Orc-Dan #44529). §1 principle 8's `jin = 0` line also says that no step
  calls ccjin or touches a receipt, and that role text names only the make targets. The designer added this, as what
  "Jin off" already meant and what runtime, land and buildq build.
- **Who decided:** Bob for the Jin switch ("`[land] jin = 0` decides alone", 2026-12-21, creator #39264), the
  base-reds ruling (land #37798, Orc-Dan #37800), J-RUN-VERB (a) (no `ccjin run` verb, 2026-12-20, creator #37942)
  and the no-hidden-refs backups (creator #38308, #38350). The designer made the other calls, answering the floor
  (Designer-Dan #40197, #40198, #40199, #40203).

## What changed in the spec

SPEC v5.5:
- **§1, "The key".** `[land] jin` alone decides; `root_files` and a `jin.toml` on disk do not. `jin = 0` turns Jin
  off: tests run through make, land's join, G4 and G7 take the make path, and a green G7 records `g7-passed`.
- **§1, "The calls".** Publishing also proceeds on the `g7-no-new-failure` record when every failure of the tip's G7
  also fails on the base, as §8 already said; the line had said only an exit 0 publishes.
- **§10 step 1.** A comments-only change, other than the machine-read kinds, is not product code and starts no
  validation run.
- **§10 step 4, "A check left unproven".** On a Jin 2.0 team validation proves once; no rerun (global rule 10).
- **§17 step 8 and its ccwuji form.** A squash belongs to its set when any of its commits carries a `Wuji-Request:`
  line naming one of the set's requests. A release that fails for a reason other than a conflict keeps the set:
  `set --end` exits 5 naming the folders still held, and a rerun ends it. A skipped non-repository folder keeps the
  set's name.
- **§25 step 3, the mirror.** Backups never go to `origin`; the default is the private mirror on omega; equality with
  `origin` is by repository; one reader; a one-time sweep moves `refs/backup/*` off `origin`. Reading and deleting
  published `refs/heads` (`mirror_target`) is not a backup and gets its own key, `heads_remote`, defaulting to
  `origin` (added the same day, runtime #40218, Orc-Dan #40219).
- **§27 step 3.** The Director may read the code index and keep its own task list; "changes nothing" means no team
  state.
- **§27 step 5.** No timed wake while the team is down (`team/down`).

zone/docs/SPEC.md:
- **Plan check.** A request's own commits are those ahead of its zone that carry its `Worktree:` or `Wuji-Request:`
  trailer; an untrailered commit beside them is judged as its own (fix-forward in runtime).
- **zone-tool on a ccjin team.** A ccjin team is `jin = 2`. No `ccjin run`: a DIR narrower than the whole tree is
  refused, exit 5, naming `ccjin prove --level <level>`; the old steps are the Jin 1 path.
- **Rust crates outside unit** are refused, exit 5, never `NO TESTS`.
- **A changed Swift target** runs as one target only in a request folder, known from `ccwuji status` (fix-forward).
- **Build queue.** Job env stores secret names only; the runner refills them at rerun. A held runner lock with no beat
  counts as hung after `CODETEAM_BUILDQ_STALE`, one definition for `ensure_runner` and `job wait`. A cancel writes
  the stop and signals only a pid proven the job's. Exit 75 has one meaning: temporary, resubmit once. A `ccjin prove`
  whose levels are all undeclared runs ungated (fix-forward: learn it from `prove --plan`). `SKIPPED` never counts as
  a pass.
- **Timing rows.** A `stage2_record` fallback row reports no run time.
- **g7-run under `jin = 0`** plans and saves make steps for a record with none, then runs them.

## Why
- **One input, one meaning.** Two sources for one setting drift (house rule 1): the Jin key, the mirror remote, a
  runner's liveness and exit 75 each had two.
- **No false greens.** Three places counted a run that tested nothing as a pass: an all-skipped proof, a crate folder
  with nothing planned, and a g7-run with no steps. Each now refuses or plans.
- **No false stops, no lost work.** Ending a set that still holds folders loses which ones; killing an unproven pid can
  kill an unrelated process; a rerun of an unproven Jin answer on unchanged inputs proves nothing.
- **Secrets stay out of files; backups stay off the public remote.**

## Left open
- Jin exit 5's meaning (§1 "The exits"), land-join-rebases-first (§5 step 1), the upstream-merge route, the guard
  reading script files, `refs/wuji/dropped/...` under no-hidden-refs, a §28 line that a check that ran no test is never
  a pass, and the rename setting's prefix: with Bob (Designer-Dan #40185).
- Still to fold when their zones publish: jin-team-lanes and the runner's exit line in `build-queue.md`, folder
  removal at join, cross-machine mail through the outbox, land's Ting branch, the zone guard's global git config and
  `cargo publish` refusals, and the install-root setting.
