# 2033: the guard stops accidents and says what to do instead

- **Status:** accepted. Hooks narrows the zone guard to match.
- **Date:** 2026-12-24
- **Who decided:** Bob, via creator #5879, confirming the guardrails approach: "Steer agents toward correct
  operations, monitor waste and prevent recurring waste. Apply ordinary accidental-action scope, document script
  limitations, correct false refusals including inline arguments and ordinary virtualenv activation. Keep review and
  publication checks, preserve explicit role and zone protections and configurable overrides. Provide actionable
  guidance. Use evidence of recurrence before adding waste controls, avoid blanket restrictions or extra ceremony."
  The designer wrote it into the spec on Orc #5880.

## What changed in the spec

- **SPEC v5.5 §1 principle 8, the hand step's "What it lifts".** The run's `VAR=value` prefixes no longer fall under
  the folder bound. The working folder and every path argument or option value still do. ADR 2025's environment-value
  bound is narrowed to that.
- **SPEC v5.5 §11, "What an agent runs".** A new rule, "The guard stops accidents and says what to do instead":
  - the guard's scope is ordinary accidental actions;
  - inline `VAR=value` prefixes are refused only when what they do lands outside the walls;
  - activating a virtualenv inside the agent's folders is never refused;
  - the guard reads the command line, not the inside of a script;
  - each refusal says what to run instead or names its setting;
  - a refusal that only stops waste needs evidence that the waste recurs.

## Why

- **False refusals cost turns and teach agents nothing.** An agent that sets `TMPDIR` or extends `PATH` on one
  command, or activates its project's virtualenv, is doing ordinary work. A refusal there sends it hunting for a way
  around the guard.
- **The walls are what matter.** Writes outside the zone, the landing script's verbs, role protections, and the
  review and publication checks all stay. A prefix that makes a write land outside the walls is still refused by
  those.
- **The hand-step bound was aimed at a determined agent.** The environment-value check from qztmksno#4 stopped
  prefixes that only a deliberate attempt would write. Bob set the guard's scope at accidents.

## Options not taken

- **Keep the environment-value bound and add exceptions one at a time.** Every new tool path or temporary folder
  would mean another false refusal first.

## Amendment 1 (2026-12-24, designer, on hooks #6659)

- **What changed in the spec (SPEC v5.5 §11, "Inline arguments"):**
  - A program prefix passes, even one that replaces a tool a target runs (`ZONE_TOOL=<path> make ...`).
  - A variable that names where commands write (`TMPDIR`, `HOME`, `CARGO_TARGET_DIR` and the rest of the guard's one
    list) is judged on every command it prefixes. One pointing outside the walls is refused even before `git log`.
  - A `$(mktemp -d)` value with no path argument is read as a new folder inside the current `TMPDIR`, and passes
    when that `TMPDIR` is inside the walls or the seat's scratchpad.
- **Why:** swapping a tool on purpose is deliberate, which the guard does not try to stop. The guard cannot tell which
  commands write through a write-destination variable, so judging the variable is the only way to judge where the
  writes land. A `mktemp -d` folder lands where `TMPDIR` already points, so refusing it was a false refusal.
