# 0288: land-verdict pushes the published base to the heads remote; the guard reads a HOME set on the line

- **Status:** built by land (verdict-publish-heads-remote) and hooks (#64); this records both.
- **Date:** 2026-12-28
- **Who decided:** the heads-remote push is creator's terms (#62697, amended #62702); the HOME reading is the designer's decision designer-guard-line-home (Orc-Dan #63089, hooks
  security finding #64).

## What changed in the spec

- **zone/docs/SPEC.md, land-verdict.** A pass pushes the exact published base commit to the heads remote as
  `refs/heads/<base>`, never forced, and reads it back. A mismatch exits 1 naming the remote, the commit and the
  read-back, and keeps the record; the retry pushes again with no test run again. No remote (`local_only`,
  `heads_remote = "none"`) or a remote named `origin` (the default) skips the push, since `origin` is ccwuji's.
  Before, the publish left the heads remote alone and a retry refused with exit 3 when the remote's base differed.
- **zone/docs/SPEC.md, command reader; lib/dan/hooks/zone_guard/SPEC.md, config pointers.** A `HOME` set on the
  line or exported is no longer refused. The guard judges with it: `~` in words expands from the session's HOME, as
  the shell does, and git's global config and aliases are read at the line's HOME.
- **Amendment 1 (2026-12-28, Orc-Dan #63292, hooks #63289 from Kong's check of ff-uzw-sed):** on a `sed -f` line a
  bare zsh glob group is refused like a glued one. zsh globs `(sed|txt)` and it can name a script file; the guard
  fails closed on what zsh expands that it does not follow (decision guard-unmodelled-shell-forms).
- **Amendment 2 (2026-12-28, Orc-Dan #63662, hooks 3832a2218; decision guard-statement-home):** `~` expands from the
  HOME the shell has there: a separate `HOME=` statement sets it, a `HOME=` prefix on the command does not. Aliases
  are read at the line's HOME and the session's, and two answers are refused; two HOME values, or one holding `$`, a
  backtick or `~`, are refused. On a zoned or walled lane a `HOME` statement or export stays a refused config
  pointer. The first text said `~` always expands from the session's HOME and that lanes were not refused; the code,
  which models the real shell and fails closed on lanes, stands.

## Why

- A published base the heads remote never received left every reader of that remote on the old commit, and a retry
  could only refuse. Pushing and reading back makes the remote match, and the retry repairs it with no new tests.
- Refusing `HOME=` blocked ordinary commands to close a gap that modelling the environment closes. The guard models
  the environment the command really runs with, the same rule as shadow_exports (decided 2026-12-27).

## Options not taken

- **Keep the exit-3 refusal and fix the remote by hand:** a person repairs every miss.
- **Refuse `HOME=` on the designer seat:** fails closed where the guard can read the answer exactly.
