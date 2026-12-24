# 0214: test-writers and coders run no tests; the zone guard refuses their make test targets

- **Date:** 2026-12-23
- **Status:** accepted. Hooks' make-runner-only is saved as 713987946 and joins after the catalog is regenerated
  (Orc-Dan #46976). Runtime's role text is runner-only-make-roles.
- **Who decided:** creator #46905 asked for one catalog correction for Tao and both Dan teams, enforced at the call.
  Orc-Dan routed it (#46914, #46976). Runtime wrote the role text (#46969), and hooks built the guard. The designer
  wrote it into the spec on Kong's sev 1 finding against `lib/dan/hooks/zone_guard/SPEC.md:82` (Coord-hooks #47182).

## What changed in the spec

- **SPEC v5.5 §4 step 2** gains "Who runs a test in a request":
  - test-writers and coders never run a test or a check of their own;
  - the lead owns the granted turn and normally sends the test-runner, and may run the targets itself;
  - red before green stays;
  - the zone guard refuses `make zone-test-one`, `zone-test` and `zone-check`, and `zone-tool test-one`, `test`,
    `check` and `job submit`, to the seven writer and coder agent types, naming the test-runner.
- `lib/dan/hooks/zone_guard/SPEC.md:82` and `:39-44` follow in the docs pass (§26), with the wording in hooks' notes
  for make-runner-only.

## Why

- **The queue counted the runs but did not stop them.** On Tao and on Dan 2.x, subagents ran make outside the lead's
  granted turn. Creator found these were role violations, not a dead-runner fallback (#46972). So the fallback
  policy did not change, and the fix belongs to the roles.
- **Role text alone did not hold.** The catalog told coders to run `make zone-check` while editing, and the
  test-writer to run its own `make zone-test-one`. Both are corrected, and the guard refuses the calls. A coder told
  otherwise by stale text gets a refusal that names the test-runner, not a silent run.
- **The lead stays allowed** (Orc-Dan #46543). The lead is the one holding the turn. Refusing it would stop the
  request, and refusing the runner would leave no one to run the test.
- **Agent type only.** No record exists of which turn the queue granted to which agent, so the guard cannot judge
  "inside the granted turn". It judges the agent type. Hooks checked that every subagent tool call carries one: 2714
  of 2714 captures did.

## Options not taken

- **Runner only, lead refused.** The lead holds the turn, so it stays allowed. So the role text does not claim
  runner-only enforcement while the lead is allowed (creator #46962; Orc-Dan's answer to it).
- **A grant record read by the guard.** That would be a new record, written by the queue and read by hooks, for no
  error the agent-type check leaves open.
