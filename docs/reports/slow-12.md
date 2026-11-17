# slow#12: why agent-a4b24aff's Stage 2 ran 15.6 min (Orc-Codeteam-jj, 2026-11-17)

Follow-up slow#12 (land/slow-tests.json): work order agent-a4b24afffbf833195 (zone, layers-change-v55), Stage 2 at
5ef185f5db. Total 934 s against R-26's 900 s. Steps from the record:

| Step | Run s | Queued s |
|---|---|---|
| integration tests (tests/integration) | 510 | 691 |
| tests zone (zone) | 420 | 745 |
| rits cli (its lane's test) | 4 | 1019 |

No test was run for this report. The selector was run read-only, as described below.

## Cause 1: the whole of tests/integration ran (the slow#11 cause, again)
I ran production's `reaching_tests` (share/codeteam_reaching_tests.py at production d200a6f, the code the landing
runner runs) on a `git archive` of 5ef185f5db. `git ls-files` was swapped for `git ls-tree` of the same commit. The
changed files were `git diff --name-only 45b31c4b 5ef185f5db` with `.md` left out.

| Changed file | Integration tests it reaches (of 58) |
|---|---|
| bin/codeteam-land | 56 |
| bin/land_v55/__init__.py | 56 |
| bin/land_v55/change_layer_changes.py | whole folder: named by no tracked file |
| bin/land_v55/manifest_at.py | whole folder: named by no tracked file |
| tests/unit/land-v55-change_layer_changes.py | whole folder: named by no tracked file |
| tests/unit/land-v55-cmd_layers.py | whole folder: named by no tracked file |
| tests/unit/land-v55-manifest_at.py | whole folder: named by no tracked file |
| tests/unit/land-v55-review-commands.py | whole folder: named by no tracked file |
| zone/tests/zone-job-mk.sh | 1 |

- **Unnamed files.** bin/land_v55 modules are loaded by `land_v55.bind` from a computed path, and unit test files are
  run by glob, so nothing names them. `reaching_tests` reads "named by nothing" as "run the whole folder"
  (codeteam_reaching_tests.py:86-87). This is the slow#11 cause (docs/reports/slow-11.md).
- **Production's planned fix (D562)** will make a test file that nothing names reach nothing. Orc-Codeteam (#4732)
  says it is being built; at production main d200a6f it is not committed, and :86-87 still return the whole folder.
  When it lands it covers the four tests/unit files. It does not cover the two bin/land_v55 modules, and it would not have saved time on this
  change: bin/codeteam-land alone reaches 56 of the 58 scripts, because nearly every integration script loads it.
  Any change to the landing tool runs about the whole folder. That is a true reach, not a selector fault.

## Cause 2: R-26 adds up steps that ran side by side
The zone step (420 s) and the integration step (510 s) are separate queue jobs, and the limit sums their run times.
R-26 is team codeteam's rule. Production decided (#4732, #4668) that the limit counts the union of the steps' run
intervals, so parallel steps count once. It is to ship with production's D554 batch rework, which is not committed yet: production main d200a6f still sums the step run times (bin/codeteam-land:1364). With the union, this
Stage 2 counts between 510 s and 934 s, depending on how far the two steps overlapped. The record keeps only each
step's queue wait and run time, not its start time, so the overlap can't be read back.

## What this asks for
Nothing new in this fork. Both causes are in production's code, and production has decided both fixes (#4732): D562
is being built, and the union counting rides with D554. Neither is committed at d200a6f. Take each verbatim at the
first production merge after it is committed (S-12); until then a merge brings no change for either cause. The four
unit-test files stop counting once D562 is in. A change to
bin/codeteam-land will still run most of tests/integration, and that is the right answer for the tool every other
landing depends on. No rule change for the designer to take to Bob.
