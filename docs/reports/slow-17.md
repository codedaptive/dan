# slow#17: why agent-ad6cd8253a2d7c6ae's Stage 2 counted 15.8 min (orc, 2026-11-23)

Follow-up slow#17 (zone orc), Stage 2 of runtime's work order agent-ad6cd8253a2d7c6ae at 5de666bf00. R-26's limit is
900 s. Source: the landing record land/wo/agent-ad6cd8253a2d7c6ae.landed.json, `stage2` rows 881-882 (zero-based). No test was run
for this report.

## Short answer
The two test steps ran one after the other in the same tree (land/itest), so their run times added up. Each was its
normal length: the same two steps ran 431 s and 512 s in slow#16.

| Step | start | queued_s | ran_s | seconds |
|---|---|---|---|---|
| tests runtime (its lane's test) | 1795446539.5 | 2 | 435 | 437.9 |
| integration tests (tests/integration) | 1795446539.5 | 437 | 512 | 950.5 |

Both started together. The runner was up this time (both rows carry the zone-tool queued/ran line). The integration
job waited 437 s, which is the runtime job's run (435 s) and its 2 s queue wait: it was held until that job left the tree. The waits were
excluded as R-26 says, but the two run intervals don't overlap, so the union is 435 + 512 = 947 s, or 15.8 min.

## Cause
Both Stage 2 keys (`lane runtime ...` and `repo tests/integration ...`) take the whole tree in land/itest, so only one
runs at a time. slow#16 (section 3; the report is not in this repository) found this in the fallback path. This record shows the
runner itself held the second job the same way.

## What fixes it
- shared's job-port-lane-repo (#13848): give the lane and repo keys ports that let the two Stage 2 steps share the
  tree. The runner uses the same port function (bin/buildq/runner/runner_start.py:10 imports job_port from share/codeteam_job_port.py), so one change covers the runner and the fallback; this run was on the
  runner.
- Option 7 in slow#16 still holds: the tests are in the right group, and neither run was slow on its own.

No rule change.
