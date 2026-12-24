# 2031: per-seat handoff privacy is deferred, and the spec says who can read a handoff

- **Status:** accepted. No code changes; the spec now describes what the code already does.
- **Date:** 2026-12-24
- **Who decided:** Bob, via creator #5799, on the designer's question handoff-moot-read-gap: "Defer per-seat handoff
  privacy. Keep existing Moot access and current command checks. No intermediary, guarded-file replacement or new
  access layer. Remove this as a Team Memory activation blocker. Document the existing visibility accurately."

## What changed in the spec

- **herdr-core §10.4, "Who sees a handoff in moot".** A handoff memory sits in the repository's MOOT, so any role
  that can read that MOOT can find it.
- **herdr-core §10.8, "Handoffs stay in the team, and only in `repo`".** Formerly "Handoffs are private". It points
  to where team access is set.
- **herdr-core §10.8.3, "What a direct MOOT tool sees".** On a moot backend, every role allowed the repository's
  MOOT server (`repo` `read` or `read-write`) can read every handoff of its team through its direct MOOT tools,
  whatever its `handoff` setting. The `handoff` setting binds only the verb and the handoff files. Nothing is added
  to close this, and it does not hold team memory back from going live.

## Amendment 1 (2026-12-24, designer, on hooks HoHoHo H6 and H7 via Orc #6375)

- **Writes follow the same ruling.** "Keep existing Moot access" covers writes as well as reads. A role with `repo`
  `read-write` can file a record under any seat's handoff key through its direct tools. No separate store, narrower
  grant or refusal by key is added (herdr-core §10.8.3, "What a direct MOOT tool sees").
- **The guard checks the action as well as the server.** A read-only MOOT tool asks for `read`; any other tool asks
  for `read-write`. A `read` role is therefore refused every MOOT write. The code already does this; the spec now says
  so ("Direct MOOT tools").
- **`Grep` on a handoff file is a read.** herdr-core §10.8.3 already refuses a read of another seat's handoff file. A
  `Grep` whose path is such a file, or a seat's `ledger/handoffs` folder, is judged as a `Read`. A wider `Grep` and
  any `Glob` are not judged. This settles the zone guard package spec's "Grep is not checked" in herdr-core's favour.

## Why

- **The promise was wider than the guard.** ADR 2015 said that only the orchestrator, the Director and the Designer
  read another seat's handoff. The zone guard judges a MOOT call by its server, though, so coordinators, leads, Kong
  and the docs seats could read handoffs with `moot_memory_search` and `moot_memory_get`.
- **Bob chose not to close it now.** The ways to close it were to move handoffs out of MOOT or to take the repository
  server from most roles. Each adds a layer or takes away tools. He deferred per-seat privacy, kept the existing
  access, and asked for the spec to say what is true.

## Options not taken

- **Handoffs leave MOOT** and are kept in the files store, where the file guard already judges them.
- **Only `team` roles get the repository MOOT server,** and the rest use the verbs.
