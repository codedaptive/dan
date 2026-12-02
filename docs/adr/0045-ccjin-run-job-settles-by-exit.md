# 0045: A run job on a ccjin team settles by its exit

- **Date:** 2026-12-02
- **Who decided:** creator #23470 (a required throughput fast pass, acting for creator under Bob's standing rules
  while he is away). Orc-Codeteam-jj routed it to buildq, and buildq #23480 chose the fix inside the runner. Written
  into the spec by Designer-CodeteamJJ, at Orc #23481.
- **What changed in the spec:** SPEC-build-job-exit gains section 3. A run job whose manifest (the
  `CODETEAM_MANIFEST` in its own `env`) has `jin.toml` among its `[land] root_files` has no record file, because ccjin's
  receipts are the record. The runner settles it from its exit alone: 0 is `done` PASS, 1 is `done` FAIL, and any
  other exit, a signal, or an adopted job whose exit is unknown is `broken`. Every other run job keeps the
  fresh-record rule.
- **Why:** the runner settled every run job that had no fresh record as `broken`, whatever its exit. A ccjin run
  writes no record, so every one settled `broken`, those ccjin had proven included (floor queue, four jobs on 12-01
  and 12-02). Lanes read `broken` as a failed G1 and stopped: htao's engines lane held three requests and the cli
  set, and jin's and mortar's lanes reported the same.
- **Reading of Bob's SPEC-build-queue:** it marks BROKEN a job whose process "died without a record". On a ccjin team
  the record is ccjin's receipts, and the run's exit carries the verdict, so "without a record" means without a
  verdict. Bob's spec is not changed.
- **Not chosen:** having zone-tool's `job submit` stop naming a record file for ccjin runs. Buildq could fix this
  inside the runner from the job's own `env`, so zonetool had nothing to change for it.
