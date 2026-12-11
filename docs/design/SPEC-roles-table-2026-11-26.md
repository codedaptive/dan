# Roles and names: the manifest's [roles] table

Status: approved design from creator #18487 (2026-11-26), which replaces creator #18432 (the `orc_name` order).
Written by Designer-CodeteamJJ on Orc-Codeteam-jj #18488. Sections 1 to 3 restate #18487; section 4 settles the
three points it leaves open (S-100).

Amended 2026-12-11 (ADR 0128): a row no longer has a persona, and the table picks no voice. SPEC v5.5 §24 (12-10,
ADR 0123) ships no voice skill and names every seat for its job. On what each seat is called, §24.3's `[seats]` table
is the newer decision: where this document and §24.3 differ, §24.3 governs.

## 1. What the table decides

- Each team's manifest gets a `[roles]` table. Each row gives one role's abbreviation and, where the session's name
  does not fit, that name.
- **Session names.** A session is named `<team>-<abbr>`. The one exception is a lane coordinator, named
  `<team>-<lane>`. SPEC v5.5 §24.3 reads every seat's name through one function from the `[seats]` table; where the
  two differ, §24.3 governs.
- **The role picks the agent's instructions**: the same agent file for every team.
- **No persona.** A row names no persona and the table picks no voice: Dan ships no voice skill (SPEC v5.5 §24.2).
- **Renames.** A team is renamed only when Bob asks, by editing its table while the team is cleanly shut down.

## 2. The defaults

A manifest with no `[roles]` table gets these rows:

| Role | Abbreviation |
|---|---|
| designer | `dsr` |
| orchestrator | `orc` |
| integrator | `int` |
| guard | `grd` |
| publisher | `pub` |
| lane (each lane's coordinator) | the lane's name |

The first user is team ccvcslib, a new team with no table, so its sessions are `ccvcslib-orc`, `ccvcslib-dsr`,
`ccvcslib-int` and so on. Its `orc_name` line is dropped once this lands.

## 3. Existing teams

An older team whose names do not fit `<team>-<abbr>` gets a table written with the names it uses today, so nothing
about it changes: one orc order writes every existing team's table in the same batch as the code that reads it.

## 4. The table's form (S-100)

```toml
[roles.orchestrator]
abbr = "orc"
name = "Orc-Moot"            # only for a name that is not <team>-<abbr>

[roles.integrator]
abbr = "int"
name = "Nagatha"

[roles.lane]
name = "Coord-{lane}"        # only for lane names that are not <team>-<lane>
```

1. **A legacy name is the row's `name` field.** When a row has `name`, the session is called exactly that;
   otherwise `<team>-<abbr>`. In the `lane` row, `name` is a pattern with `{lane}` for the lane's name, because one
   row covers every lane: today's coordinators are all `Coord-<lane>` (`bin/land_v55/session/roles/coord_name.py:8`).
   The lane row has no `abbr`: the lane's own name takes its place. The tables written for existing teams carry
   `name` on every row whose name does not fit: for moot, `Orc-Moot`, `Designer-Moot`, `Nagatha`, `Kong`,
   `Backporter`, `Perkins` and `Coord-{lane}`. A new team writes no `name`.
2. **A row ties to a session by role.** The key under `[roles]` is the role. Each `[[assistants]]` entry names its
   role in `role` (today only designers set it, `_TeamSessions.py:19`; the same orc order writes it for the rest)
   and keeps what is per team: model, effort, tier, permission mode, home, links, compaction. Its `name` goes: the
   name comes from the table. The orchestrator has no `[[assistants]]` entry and lanes come from `[[lanes]]`; both take
   their rows by role all the same. The role, not the entry, decides the agent file, since the agent file is the same
   for every team.
3. **Case is kept exactly as written.** A default name is the team's id (the manifest's file name) and the
   abbreviation joined by `-`, both as written: `ccvcslib-orc`, as #18487 writes it (#18432's `Ccvcslib-Orc` is
   replaced). A `name` field is used exactly as written, so `Orc-Moot` stays `Orc-Moot`. Names are matched exactly
   wherever a message is addressed.
4. **Roles beyond the defaults.** A team that runs a session in another role gives it a row of its own, with its
   abbreviation (moot's security reviewer: `[roles.security]`, `abbr = "sec"`, `name = "Perkins"`). In a table, a
   default role the table leaves out takes its default row.
5. **One session per role row,** except `lane`, which gives one coordinator per lane. A lane's name may not equal an
   abbreviation in the same table, so no two sessions share a name; the manifest check refuses a table that would
   give two sessions one name.

## 5. Who builds it

Orc-Codeteam-jj's plan (#18488): shared builds one name resolver in `share/` that runtime, hooks and the loop all
read; runtime, hooks and the loop switch to it; one orc order writes every existing team's table and the missing
`role` lines, in the same batch, so nothing renames.
