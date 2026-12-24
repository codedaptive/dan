# 0205: a manifest with no ZONE_CHECK_CMD key is refused at the check slot

- **Date:** 2026-12-23
- **Status:** accepted
- **Who decided:**
  - the designer, answering Orc-Dan #46642 (option a), which land (#46636), Kong (severity 1) and Orc-Dan
    recommended;
  - creator's BUG #46174 asked for no default and no bypass.

## What changed in the spec

`zone/docs/SPEC.md`, the G7 check slot (`check_slot_command`, `g7_check_step`) and `codeteam-land <m> g7-check`:
- **A manifest whose `[env]` has no `ZONE_CHECK_CMD` key** gets no default. The check slot refuses with one line
  naming the team and the missing key `env.ZONE_CHECK_CMD`. It exits non-zero, with no traceback, and the landing
  does not go on without its check.
- **An empty key** is a make-only team's setting: `make check`, one step per folder, as before.
- **A `g7-check` run with no `ZONE_CHECK_CMD` in its environment** refuses the same way. A hand run is the usual
  case.

## Why

- **A missing key is a setup fault.** A missing key used to behave like an empty one. So a team that never set the
  key ran `make check` without anyone choosing it, and a team with no `make check` ran no check at all. Nothing said
  the check had gone. Kong rated that severity 1: a combined-test step passed without the check its team needed.
- **Setup already treats the key as required.** Creator's BUG #46174 asked for no default and no bypass. Its setup
  half, runtime's order setup-names-zone-check-cmd, makes `codeteam-check-team` and `ccdan init` report a manifest
  without the key as a missing prerequisite. If the check slot read a missing key as make-only, it would contradict
  that setup check.
- **No team's check changes.** A team that set the key runs exactly as before, and a make-only team keeps its
  behaviour by setting the key empty. So no gate's content and no check rule changes. Only a manifest missing the key
  is refused, and that is creator's setup to fix with no wait on Bob (product.md, team setup).
- **Before this publishes,** creator confirms that every live manifest has the key, set empty for a make-only team.
  Otherwise a team's next landing stops at the refusal.

## Options not taken

- **(b) make-only for a missing key on the landing path, refusing only on hand runs.** This was the first build,
  joined at a88cab8e9. It keeps the silent fallback on the path that matters, the landing.
