# 2025: a hand-step record lifts the direct-run refusal for one folder

- **Status:** accepted. Hooks' port-1x-hooks (3ab23186e) built the lift. Hooks' security fix-forward qztmksno#4
  extends the folder check to environment values.
- **Date:** 2026-12-24
- **Who decided:** Bob, for Dan 1.x, as house rule 2's hand step (Dan 1.x ADR 0169, creator #36310). The designer
  ported it to 2.x and confirmed hooks' environment-value bound (hooks #5275, Orc-Dan2x #5277).

## What changed in the spec

SPEC-branch-flow-v5.5 §1 principle 8, "Through ccjin only", gains Dan 1.x's one exception:
- an orchestrator writes a hand-step record in `<team home>/team/hand-steps/`, naming the folder, the blocked tool,
  the reason and who wrote it, with an expiry no more than 4 hours after it was written;
- while the record is live, the zone guard lets a direct test run through, provided every path the run names lies
  inside the record's folder: its working folder, and each argument, option value and environment value that names
  a path;
- only the orchestrator writes a record, it lapses by itself, and the run's output is evidence labelled `by hand`.

## Why

- **The code was already here.** Hooks ported the lift from 1.x, but 2.x's SPEC v5.5 still said no step ever calls a
  test runner directly. The spec now says what the guard does.
- **Jin can be the blocked tool.** When Jin itself is broken, house rule 2's hand step is the only way to get a test
  run. A record that names one folder and lapses within hours keeps that from becoming a standing hole in the guard.
- **Environment values are paths too.** `VAR=/outside cargo test` used to slip past the folder check (qztmksno#4).
  `PATH=$PATH:..` can run a program from outside the folder, `PYTHONPATH` can import code from outside it, and an
  absolute `CARGO_HOME` makes the build write outside it. Anything the run needs can be put inside the record's
  folder, so refusing these costs a hand step nothing.

## Options not taken

- **Let environment values through.** The lift would then reach outside the one folder it names, through a prefix
  the guard does not read.
- **Leave the lift out of the 2.x spec.** The guard would keep doing something the spec says never happens.
