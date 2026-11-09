# Brief: three kinds of test, and where each one runs

From Bob, 2026-11-09, written up by the creator. For team codeteam (process and spec), Designer-Model (catalog and
roster) and every product team. Nothing here is built yet. Section 7 holds Bob's answers.

## 1. The definition (Bob's words; goes into the rules every agent loads)

A unit test checks one small piece of code, such as a function or a class, in isolation from everything outside it,
and gives the same answer every time it runs.

- **Small scope:** it exercises one behaviour of one unit, so a failure points at one place.
- **Isolated:** it makes no network calls, uses no real database or live service, and doesn't depend on other tests
  or on the order they run in. Collaborators are replaced with fakes, or are simple enough to use directly.
- **Deterministic:** it doesn't depend on timing, sleeps or machine load.
- **Fast:** it runs in milliseconds, so the whole set can run on every change.

Anything that crosses those lines is a different kind of test. An integration test checks that several units or a
real dependency work together. A validation test measures performance or accuracy. A test proves the code produces
an outcome; it never measures how fast. A busy machine is never a reason for anything: a test that cannot pass on a
busy machine is in the wrong group.

## 2. The three kinds

| Kind | Who writes it | Where it lives | When and where it runs |
|---|---|---|---|
| Unit | Coders | The unit group of the package's tests | Every change and every landing, on the working machine |
| Integration | Nagatha (the integration builder) | The integration group | On the quiet machine |
| Validation (performance, accuracy) | The repo orchestrator | The validation group | On the quiet machine: benchmarks and before a release |

## 3. How it works

- Every test package has three groups: `unit`, `integration`, `validation`.
- The test command takes one parameter naming the group. The default is `unit`.
- A coder's own runs and the landing check use `unit` only. Nothing in the other two groups can hold up a landing.
- **A test in the wrong group is moved when it is seen.** The move is a small patch that rides with the work that
  found it. It is not a failure and it blocks nothing.
- A failing integration or validation run is fixed forward: a new work order to the zone that owns it. Nothing that
  landed is undone.

## 4. Fixing the tests we already have (one pass per repo)

1. A scout on a small, cheap model reads every test against the definition. It runs nothing. For each test it
   reports the group it belongs in and the line that decides it (starts a process, opens a real database, sleeps,
   measures speed). It goes by the code; recorded times are only a hint.
2. Nagatha collects the results and sends each zone's coordinator one list: move these tests to these groups.
3. A zone with work in flight makes the moves itself, as one mechanical work order.
4. For a zone with no work in flight, a subagent of Nagatha's makes the moves in Nagatha's own work order, landed
   through the landing tool. Limits: moves only (a test that must be rewritten to become a unit test goes to the
   zone as a request), and the coordinator is left a note of what moved and why.
5. First kit: GeniusLocusKit (proposed), to see how accurate the scout is, then the rest.

## 5. Who does what

| Part | Owner |
|---|---|
| The definition in the rules file every agent loads; the test writer's and coders' instructions; the testing skill's "fast tests" paragraph (today it says "over 5 seconds run alone ... or carries its reason as a comment": both parts go) | Designer-Model, Bob reading before install |
| The scout and the mover as Nagatha's subagents, with their models; Nagatha's and the repo orchestrator's instructions for writing integration and validation tests | Designer-Model |
| Spec v5.1: the three kinds, the landing check runs the unit group only, fix forward | Designer-Codeteam |
| The shared test command's group parameter; the landing check passing `unit`; integration and validation runs sent to the quiet machine; Nagatha's v5 role text | The creator, as codeteam work orders |
| Each repo's own test command honouring the parameter (Swift: a named test folder per group, which moot's packages already have; Rust, Python and TypeScript: each team proposes its way) | Each team's orchestrator and tooling zone |
| Dispatch to the teams, and tracking the pass | Orc-Codeteam |

## 6. Taken out when this is in

- The 6-hour limit on moot's landing check, and codegraph's list of "known failing" test files (the creator's).
- The `// slow: <reason>` comment as a way to keep a slow test in the unit run (826 in moot).
- The check for slow tests at landing that another session began (work order slow-tests, decision 275): withdrawn.

## 7. Settled by Bob, 2026-11-09

1. **Integration tests in aimodel, bench, codegraph, codeteam and tessera:** each gets a Nagatha. Designer-Model
   installs the integration-builder agent for those five products; the creator then adds her to their manifests.
2. **The quiet machine:** AlphaMini, when it is free (it is training models now). Until Bob says it is ready,
   integration and validation runs stay where they run today, and their failures hold nothing up.
3. **When integration and validation run:** both each night and before a promotion, for now. To be revisited.
4. **First kit for the pass:** GeniusLocusKit (the creator's pick: it has the slowest tests, 1,856 in one package).

Also settled: the unfinished check for slow tests at landing (work order slow-tests, decision 275) is withdrawn.
This brief replaces it. Its changes are kept in `~/devlop/scratch/withdrawn/slow-tests-2026-11-09.patch`.
