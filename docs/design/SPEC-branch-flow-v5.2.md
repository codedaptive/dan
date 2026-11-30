# Branch flow v5.2: work, landing, testing, review, promotion

Status: draft, agreed with Bob 2026-11-10. Built 2026-11-10, Stages 2 to 7 (v2/DECISIONS.md 315, 317 and 319 to 325); R-24's amendment is work order v52-r24. Amended 2026-11-10 (Bob): Stage 7's restart after a promote; Stage 6 step 1, open fix work orders no longer stop validation (R-24).
Superseded by SPEC-branch-flow-v5.4 (agreed with Bob 2026-11-10) for branches, landing, review and promotion. This file stays as the record of v5.2 as built.
Replaces the landing and testing sections of SPEC-branch-flow-v5.1 (§4 the check before a merge, §8 the full test run, and the review rules). Worktree cutting, warm clones and disk cleanup stay as in v5.1 §2.

## Test groups

| Group | Reaches | Written by | Runs in |
|---|---|---|---|
| Unit | One zone only. Isolated, deterministic, milliseconds | The coder | Stage 1 |
| Integration | The edited zone and its direct dependents | Nagatha | Stages 2 and 4 |
| Validation | Performance and accuracy | The repo's orchestrator | Stage 6 |

## Hang rule (value proposed, not yet approved)

A test with no output and under 1% CPU for 10 minutes is killed and recorded as hung. Hung counts as a failure. Nothing else is ever killed: no time limit applies to a test that is making progress.

## Stage 1: Work

**Who:** the coder (lead, with subagents). **Where:** the work order's own worktree, cut from `integration` by `wo-cut`.

1. Write the code and its unit tests.
2. Run the zone's unit tests with `zone-tool test` (unit group). zone-tool records the result against the commit.
3. Repeat until they pass on the final commit. Every subagent has finished.
4. Run `codeteam-land land <wo>`. That starts Stage 2.

## Stage 2: Integration check before landing

**Who:** the `land` command. Its test jobs go through the build queue. **Where:** the same worktree, with a warm build.

1. Look up zone-tool's record for the final commit. No passing unit-test record: run the zone's unit tests now.
2. Merge the current `integration` into the work order. Record that integration commit as B.
3. Conflict: print the files and exit 2. The coder resolves it and runs `land` again.
4. The merge brought changes into the zone's own files: run the zone's unit tests again. They fail: print the failures and exit 3.
5. Compile the zone and its direct dependents.
6. Run the integration tests that connect to the edited zone: the zone's own, and its direct dependents'.
7. Apply the hang rule.
8. Compile fails, a test fails, or a test hangs: print the failures and exit 3. The coder fixes it and runs `land` again.
9. All pass: write the queue entry: work order, tip commit, B, and the zones whose integration tests ran. Exit 0.

## Stage 3: Landing

**Who:** the team's landing runner (`<prefix>.codeteam-land.<team>`, the prefix as SPEC-launchd-labels gives it), one queue entry at a time. **Where:** no worktree. It only moves the `integration` pointer.

1. Take the oldest queue entry.
2. Merge the work order's tip into the current `integration` with git.
3. Conflict (possible only if integration moved since B): send it back to the coder with the files. The coder resolves it and runs `land` again.
4. No conflict: move `integration` to the merge commit, M. Delete the worktree.
5. List the commits that landed between B and M.
   - None of them changed the zones tested in Stage 2: Stage 2's result holds for M. Send the work order to Stage 5.
   - Any of them changed those zones: add M to `land/recheck.jsonl` with this work order, the overlapping work orders and the zones. The work order is landed either way and is never sent back.

## Stage 4: Recheck after an overlapping landing

**Who:** the recheck runner, a launchd job per team. **Where:** `team-<name>/land/itest`, a permanent worktree whose build output is kept between runs. The build queue's disk sweep, kept as a backstop (creator #14917, 2026-11-23, part 4), removes that build output only when no run holds the clone and free space is below the land floor (`LAND_DISK_MIN_GB`); it is rebuildable cache.

1. Take the oldest line in `recheck.jsonl`.
2. Check out M in `itest`. Later landings do not touch this folder.
3. Compile the listed zones and run the same integration tests Stage 2 ran, under the hang rule.
4. Write the result to `land/integration-results.jsonl`: M, the work orders, and per test: pass, fail or hung, plus seconds.
5. All pass: send the work order to Stage 5.
6. A test fails or hangs: open one fix work order for the landed work order's zone, naming the test, M and the overlapping work orders. If a fix work order is already open for that test, add M to it instead. The work order still goes to Stage 5.
7. A test with an open fix work order now passes: close it.

## Stage 5: Review

**Who:** Kong, in landing order. **Where:** the work order's own changes, from `refs/landed/<wo>`.

1. Review the work order's own commits.
2. No findings: record "reviewed" in `land/reviews/<wo>.json`.
3. Findings: open one fix work order per finding for the owning zone, then record "reviewed, fixes open".

No review happens before landing. Integration is private to us; nothing reaches `develop` without passing this stage.

## Stage 6: Validation

**Who:** the validation runner. **Where:** the build box, in its own permanent clone.

1. Take the newest `integration` commit where every landed work order up to it is reviewed and no recheck is open.
   - Amendment (Bob 2026-11-10, R-24): open fix work orders no longer stop validation. Only Stage 7 waits for every
     fix to close before it promotes.
2. Run the validation tests under the hang rule.
3. Write the result to `land/validation-results.jsonl`.
4. Compare each test with the previous run. Newly failing: open one fix work order for the owning zone. Already failing with one open: add the commit to it. Now passing: close it.

## Stage 7: Promotion

**Who:** the validation runner, automatically.

When a commit passes Stage 6 with no new failure and no open fix work order, move the team's base branch (moot: `develop/1.1.x`) to that commit.

### Restart after a promote (amendment, Bob 2026-11-10)

codeteam's base is `main`, which every team runs. After a promote, Stage 7 restarts what runs the code the promote changed: the team loops whose code changed, as R-8 has it, and the landing runners, recheck runners, validation runners and the build queue whose programs changed (S-53).

1. Stage 7 restarts a landing runner, recheck runner, validation runner or the build queue only when that one has no Stage 2, Stage 4 or Stage 6 job running.
2. If one is running, Stage 7 waits for that job to finish, then restarts it.
   - Clarification (S-55): while its restart is pending, that runner or the build queue starts no new Stage 2, Stage 4
     or Stage 6 job. Those jobs wait in the queue, and start once it has restarted. Without this, a busy queue keeps
     starting new jobs and step 1 is never true (Kong spec-v52-stage7-restart#1).
   - Superseded for the build queue (Bob via the creator, #4838, Q-buildq-drain (a); D584): the build queue is
     restarted at once, since it adopts the jobs it was running; nothing waits for its restart. The landing, recheck
     and validation runners keep this rule.
3. Each restart is posted on General with the runner's name and the job it waited for (every job, when it waited for more than one).

Reason: on 11-10 the builder's scripts restarted runners in the middle of a check. That left test jobs with no owner and a stale lock on the full run. codeteam promotes its own main, so Stage 7 restarts its own runners and the build queue that aimodel shares.

## Removed from v5.1

| Removed | Where it lived |
|---|---|
| The shared landing tree, reset and wiped before every batch | `landing_tree()` |
| Batches of work orders checked together, and bisecting a failed batch (as built at 929dd2c (D553-D565): Stage 2's integration step runs once per batch at queue-run, on `integration`'s tip; a failed batch is neither bisected nor rerun: matched entries go back, the rest land, and an unmatched failure becomes a fix finding for the zone that owns the failing step) | `land_batch()`, `[land] batch_max` (moot: 24, D296) |
| Every reached zone's tests run inside the landing check | `gate()`, `zone_tests()` |
| Stopping the queue when integration fails on its own | `check_base()`, `base-red.json` (D263) |
| Reviews before landing, and re-requesting a review when integration moved | `blocking_reasons()`, `stale_review()` (D302, D308) |
| "A test run ended by a time limit is unfinished, not failed" | D285 |
| Promotion by written reason without a passing run | D287 |
| Time limits on test runs: 6 hours, 90 minutes, 15 minutes | `step_timeout_s` (D269), `--timeout 5400`, `tests_timeout_s` |
