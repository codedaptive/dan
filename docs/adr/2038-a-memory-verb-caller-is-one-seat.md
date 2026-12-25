# 2038: a memory verb's caller is one seat

- **Status:** accepted. Loop built it (published at c5557a527).
- **Date:** 2026-12-24
- **Who decided:** the designer, on loop #7130 and Orc #7156 (Kong's fix-forward nqvzlowmyvtkwmxrlvkoqnqrpxwxqtut#5 on
  loop's handoff-read-shared-display-2).

## What changed in the spec

- **herdr-core §10.5, the hook team.** `Team.session(name)` returns the seat whose key is the name, else the first seat
  that answers it in `team_hook`'s order (the orc, the assistants in manifest order, the lanes), else `None`, and never
  raises. `Team.answering(name)` lists every seat that answers the name. A caller that needs exactly one seat uses
  `Team.answering` and refuses when it lists more than one.
- **herdr-core §10.8.3, "A caller is one seat".** `handoff`, `decide` and `milestone-status` refuse a
  `CODETEAM_SESSION` that names a display name two seats share, naming their seat keys, and one that names no seat of
  the team. Both refusals come before any access check and end "nothing was read or written."
- **herdr-core §10.8.3, "A named target is one seat".** The shared-name refusal of `handoff --read` reads and writes
  nothing.
- **herdr-core §10.8.3, "Every seat counts".** The loop's API-error check never reads an external seat.

## Why

- **A shared display name must not pick a seat for access.** §10.8.2 says aliases are never read for access, and the
  named target of `handoff --read` already had to be one seat. The caller had no such rule: a `CODETEAM_SESSION`
  holding a name two seats share took whichever seat the lookup met first, and was checked with that seat's access.
- **Callers that need no access still need an answer.** The hook's brief and the API-error check only need a seat to
  name, so `Team.session` keeps its first-match answer and no longer raises. The verbs that check access ask
  `Team.answering` instead and refuse the ambiguity.
- **The code was published without a spec line,** so Kong filed the missing line and its record as a fix-forward.

## Options not taken

- **`Team.session` raises on a shared name.** Every caller would then have to handle the error, including the hook
  and the API-error check, which have no use for the refusal.
