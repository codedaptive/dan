# 0229: Job cancel leaves a fallback job to its own stop

- **Status:** accepted. Zonetool built it in cancel-no-fallback-signal (joined baaef1a02): no fallback job is signalled
  by `job cancel` on any team.
- **Date:** 2026-12-24
- **Who decided:** the designer, answering Orc-Dan #48755 (moot d567b1fe): option (b), on Orc's condition that
  the fallback's own stop read escalates, which it does. From Kong's sev 1, medium confidence. Corrected on Orc-Dan
  #48776 (moot f5840d9c).

## What changed in the spec

zone/docs/SPEC.md, the job record's `stopped` row:
- **A fallback job gets the stop and no signal from `job cancel`, stamped or not.** The fallback run, which is the
  job's pid, reads the stop within a tick. It SIGTERMs its test's tree and SIGKILLs it 10 s later, on every team:
  `stop_tree` in `cmd_test_run.py`, and on a ccjin team in `run_proof` (576dd2a7d). The cancel of an unstamped
  fallback already took this path.
- **What a cancel records.** The job settles broken with reason `cancelled`. Off a ccjin team the run is also
  recorded BROKEN in the test record. On a ccjin team no test record is written, as for every run there.
- **A run job the runner started is unchanged.** The cancel SIGTERMs a pid that `dan.model.job_alive` verifies, and
  the runner sends the SIGKILL.

## Why

- **The cancel's SIGTERM killed the escalation.** `kill_tree` on a fallback job's pid reaches the fallback run
  itself, and SIGTERM ends it before its stop read runs. Then nothing sends the SIGKILL, and a test that ignores
  SIGTERM keeps running with no record (Kong). For a runner job the escalation lives in another process, the
  runner, so the same signal is safe there.
- **One owner of the stop.** The fallback run holds the test's pid, its log and its record. Letting it do the whole
  stop gives one path for stamped and unstamped fallbacks alike, and it needs no new waiting in `job cancel`.
- **Rejected (a), a cancel that waits and SIGKILLs.** It would be a second owner of the escalation, and `job cancel`
  would block for 10 s. A SIGKILL from it would also land on the fallback run before that run could write the
  record.
- **Rejected (c), keeping it as built and recording the gap.** A test that outlives its cancel holds a build slot
  and its folder with nothing tracking it.
- **No test record on a ccjin team.** A ccjin team's runs leave their record as ccjin receipts, and zone-tool writes
  no test record there (zone/docs/SPEC.md, test records and `bin/zone-tool on a ccjin team`). A cancel is no
  exception, so the job file alone records the cancel.

## Correction (2026-12-24, Orc-Dan #48776)

The first text kept the cancel's SIGTERM for a Jin team's stamped fallback, until "zonetool's fix-forward" made that
fallback read the stop. It read `lib/dan/zone/CONDITIONS.md:197`, which was out of date. The Jin stop read already
existed (`run_proof`, 576dd2a7d), so the exception was never needed, and it is removed. The first text also said
that every cancelled fallback is recorded BROKEN. That contradicted the ccjin-team rule above, which stands.
