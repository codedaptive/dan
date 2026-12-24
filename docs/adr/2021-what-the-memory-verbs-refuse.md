# 2021: what the memory verbs refuse, and what each refusal says

- **Status:** accepted. Shared's verb-access (#4343) and runtime's question-access build to it.
- **Date:** 2026-12-23
- **Who decided:** the designer. The questions rule and the no-seat refusal answer runtime #4230 (Orc-Dan2x #4232).
  The refusal text and the central team name answer shared #4343 (Orc-Dan2x #4348). They follow ADR 2015's access
  table and ADR 2020's MOOT-only central.

## What changed in the spec

SPEC-dan-2x-herdr-core:
- **§10.8.2, questions follow `repo`.** `codeteam-question list` and `check` need `read`, and `ask`, `answered` and
  `withdraw` need `read-write`. Questions have no setting of their own, and the status bar's count is never gated.
- **§10.8.3, a caller with no seat is refused.** Program code acting for a seat passes that seat's key.
- **§10.8.2, the no-role refusal names the manifest file and the key it looked for.**
- **§10.8.2, one check.** Every verb asks `verb_access` through the `memory_check` port.
- **§10.8.1, a central team name** must be nonempty, with no whitespace, or it is refused naming the team. The
  folder-only rules (no `/`, `.` or `..`, `|` or newline) left with the central folder (ADR 2020).

## Why

- **Questions had no row.** Without one, `codeteam-question` refused everyone. Questions live in the repository's
  file, so they take `repo`'s setting.
- **A seatless pass is a bypass.** If a caller with no `CODETEAM_SESSION` passed, any agent could clear the variable
  and get through.
- **A refusal should say how to fix it.** The seat's role comes from the manifest's `[[assistants]]` entry, so the
  refusal names that file and the key, as §10.8.6's refusals name their file and key.
- **Teams share one central MOOT.** A team name with a space would let `decision <team> <subject>` read two ways,
  so one team's record could be taken for another's. The path and line rules guarded a folder that no longer exists.

## Option not taken

- **Drop the central team-name check altogether.** With every team writing to one store, an ambiguous name is the one
  way two teams' records could collide.
