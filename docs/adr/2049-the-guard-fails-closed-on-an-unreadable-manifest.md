# 2049: the guard fails closed on an unreadable manifest

- **Status:** accepted.
- **Date:** 2026-12-25
- **Who decided:** the designer, confirming hooks' pick in ff-director-fail-closed (#9909) as Orc #9912 brought it.

## What changed in the spec

- **SPEC v5.5 §11** gains "A team manifest the guard cannot read". When the team manifest is missing, unreadable or
  unparsable, the guard refuses every write and every Bash command for each staff session (`CODETEAM_SESSION` set,
  outside the full lane check) except the orchestrator's. The refusal names the manifest and says team setup is
  creator's to fix. `Read`, `Glob` and `Grep` still pass.
- **herdr-core §14 "The guard"** says the Director is known only from the manifest and points to that bullet.

## Why

- The guard read an unreadable manifest as an empty table. A Director then looked like an ordinary staff seat and got
  its writes: the read-only rule failed open. Every staff seat's rights come from the manifest, so the guard cannot
  give any of them the right ones without it.
- §11 already fails closed on a Wuji folder record it cannot read. The manifest is the same kind of input, so it gets
  the same rule, and missing evidence never counts as a pass.
- The cost is small. With no readable manifest, `codeteam-land` and `codeteam2 say` on this team cannot run either, so
  staff seats lose little that still works. The orchestrator is known from its zone, and its request to creator names
  team codeteam's manifest, so it can still report the fault and get it fixed.

## Options not taken

- **Fail closed for the Director alone.** The guard cannot tell which session is the Director without the manifest.
- **Keep Bash's read commands open.** Telling a Bash read from a write takes the same checks that read the manifest's
  settings. Refusing Bash while `Read`, `Glob` and `Grep` stay open is simpler, and those three cover reading.

## Amendment 1 (2026-12-25): an allow-list, not a list of refusals

- **Who decided:** the designer, on hooks' ff-director-fail-closed (694e79de5) as Orc #10161 brought it. Hooks also
  refused `Agent`, `Task` and unknown tools, which the first text did not name.
- **What changed in the spec:** SPEC v5.5 §11 states the rule as an allow-list. `Read`, `Glob`, `Grep` and the
  session's own task list pass. Every other tool is refused, `Agent`, `Task` and unknown tools included.
- **Why:** failing closed means passing only what is known to be safe. A list of refusals leaves open every tool it
  forgot, and a new tool would arrive unguarded. A subagent started under the fault would meet the same refusals, so
  refusing `Agent` and `Task` costs nothing that works. The task list stays open as §14 keeps it open for the
  Director: it writes nothing outside the session.
- **Option not taken:** refuse only writes and Bash, and let other tools through. That fails open for any tool the
  guard does not know.
