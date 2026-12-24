# 2034: a memory verb refuses a caller of another team

- **Status:** accepted. Shared builds the check in `verb_access`. Runtime sets `CODETEAM_TEAM` at launch.
- **Date:** 2026-12-24
- **Who decided:** the designer, on Coord-shared #6021 and Orc #6304 (Kong's question on shared's verb-access-team).

## What changed in the spec

- **herdr-core §10.8.3, "A caller of another team is refused".**
  - At launch, runtime sets `CODETEAM_TEAM` to the team name of the manifest the seat was started from, and a
    subagent inherits it.
  - `verb_access` refuses when that differs from the team of the manifest the verb was handed, and when it is unset
    or empty. The refusal names both teams, or the missing variable.
  - Program code that acts for a seat passes its own manifest's team.
- **The same section.** The verbs read `CODETEAM_SESSION` and `CODETEAM_TEAM` from the environment as given. The zone
  guard does not refuse a command-line prefix that sets either one.
- **herdr-core §10.8.3, "A named target is one seat".** `handoff --read` takes a seat key, or a display name that only
  one seat has. A display name two seats share is refused.

## Why

- **A seat key does not name a team.** Every team has an `orc`. Team A's orchestrator running `decisions` or `handoff
  --read` against team B's manifest passed whenever B's orchestrator role allowed the read. herdr-core §10.8.5 item 2
  says that caller is refused, and nothing in the code checked it.
- **The check is for mistakes.** Pointing a verb at the wrong manifest is an easy slip, and the check stops it with a
  plain reason.
- **Setting the variables by hand is not a mistake.** A prefix such as `CODETEAM_TEAM=other` is deliberate. Bob set
  the guard's scope at accidents (ADR 2033). The orchestrator's own preflight (§10.8.7) sets `CODETEAM_SESSION` on
  purpose.

## Options not taken

- **The zone guard refuses a `CODETEAM_TEAM` or `CODETEAM_SESSION` prefix on the memory verbs.** That would add a
  check against deliberate bypass, which ADR 2033 puts out of scope, and it would break the preflight.
- **Read the caller's team from the seat key alone.** Seat keys repeat across teams.
