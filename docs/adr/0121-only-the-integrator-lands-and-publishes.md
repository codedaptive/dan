# 0121: Only the integrator lands and publishes

- **Date:** 2026-12-10
- **Who decided:** Bob, on decision 2 of the Dan charter gap list ("agree", via creator #30157): "The grants stay:
  charter always-true 4 now names them". Orc-Codeteam-jj #30207 asked for the line (hooks #30165); the designer wrote
  it.
- **What changed in the spec:** SPEC v5.5 §11, "What an agent runs", gains "Only the integrator lands and publishes":
  - **The raw verbs.** `ccwuji land`, `publish` and `publish-hotfix` are refused to every session but the integrator's
    (the manifest assistant whose agent is `integration-builder`; its subagents are not exempt).
  - **The landing steps.** The `codeteam-land` steps that run them (G6 to G8) are the integrator's too.
  - **The exceptions.** The charter's two go through `codeteam-land` only: the orchestrator's `land-change --all`
    before G7 starts, and the hotfix for creator and the orchestrator.
- **Why:** The charter's always-true 4 is "Only the integrator runs `ccwuji land` and `ccwuji publish`, with two
  exceptions the spec grants". The guard refused those verbs to lane sessions only
  (`share/claude-hooks/zone_guard/check_ccwuji.py:36`). Nothing stopped another session from running them, or the
  `codeteam-land` steps that wrap them.
- **The designer's call:** the line also gives the integrator the `codeteam-land` steps from G6 to G8, not just the
  raw verbs. Those steps run `ccwuji land` and `ccwuji publish`, so a session running them runs the verbs. Orc's
  request named the raw verbs and the two grants. Hooks and land map the steps.
