# 0221: a G7 comparison rerun that is a tool fault leaves the landing waiting

- **Date:** 2026-12-23
- **Status:** accepted. Land's hotfix rerun-plan-grouped-make (5f8ab370f) carries the exit. Land owes a fix-forward:
  structured per-test reports on reruns.
- **Who decided:** the designer, on Coord-land #47690, taking land's pick over Kong's reading. It follows from
  creator #47267 (Jin batch 25897: rerun commands that did not parse were taken as test evidence) and Orc-Dan #47272.

## What changed in the spec

SPEC v5.5, beside "A fail that names no failure", gains "A comparison rerun that is a tool fault":
- a rerun that does not parse, does not start, or does not run every requested ID is no evidence;
- `land-verdict` exits 5 with a fault line, moves nothing and sends nothing back, and the landing waits;
- an ID counts as run only on a per-test record. Runners whose logs name no per-test passes count only once land
  reads their structured report.

## Why

- **Kong's reading.** §28 step 1 says a caller never treats a tool fault as a stop. The rule is about blame. A
  tool fault must not send work back, fail a squash or charge a zone as if a test had failed. The halt does none
  of that. What it withholds is a publish that would rest on a comparison that never ran. §28 step 1 also says
  missing evidence never counts as a pass. The spec already makes the same call for "A fail that names no failure":
  the landing waits until G7 records its failures by test. A rerun that ran nothing is the same case.
- **The Jin case.** At batch 25897, `CARGO_TEST_ARGS` sat outside the subshell of recorded make commands, so neither
  command parsed. The trial "assigned" every requested ID when none ran. Without this rule, that empty run could
  become `g7-no-new-failure` and publish a regression.
- **Runners without pass lines.** Proving a failing test also fails on the base needs a failure line naming it,
  which every runner gives. Proving that a test passed needs evidence that it ran. A log silent about passes cannot
  tell a pass from a test that never ran. Counting silence as a pass would bring back the false comparison. So
  those reruns fault until land reads the runner's structured report. All three named runners can write one.
- **The citation.** Kong was right. "A run that did not finish is no finding" is in §10 step 4, not §8 step 4.
  The new bullet cites it there.

## Options not taken

- **Treat the tool fault as a new failure and send the squash back.** That charges a zone for a broken rerun
  command, which §28 step 1 forbids.
- **Publish on the earlier G7 record.** It holds failures with no comparison, so publishing on it is a pass from
  missing evidence.
