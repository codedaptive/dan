# 2015: team memory in two scopes, the repository's and the central, on MOOT and on files

- **Status:** accepted, not built. Bob approved the role table's defaults as the starting configuration (creator
  #3864).
- **Date:** 2026-12-23
- **Who decided:** Bob confirmed that Dan 2.x includes MOOT memory, with one central system MOOT and one per repository
  (creator #3033). Creator settled the designer's open points (#3147). The designer wrote the design (proposal #3106).
  This extends ADR 2004 and ADR 2007.

## What changed in the spec
- **New: herdr-core §10.8.** Two scopes, `repo` and `central`, each on MOOT and on files:
  - each port instance is bound to one store, at separately configured addresses and folders;
  - `repo` is the default, and `central` is used only when the caller names it;
  - handoffs are private and only in `repo`, and questions stay in the repository's file.
- **A role access table** that keeps decisions and milestone status apart from handoffs:
  - the catalog sets each role's default, and the manifest may only narrow it;
  - nothing widens access on its own;
  - named reads stay in the caller's team, and the import writes only to `repo`;
  - the values live in the catalog's policy file, `products/<product>/memory-access.toml`, keyed by each role's stable
    agent key, so a policy change needs no code edit;
  - a seat resolves to its role through its `[[assistants]]` entry, and a subagent through its agent type. Display
    names and persona names are never read for access (creator #3864).
- **Enforcement** in the verbs and in the zone guard, covering direct MOOT tools and direct files.
- **Isolation tests** in the one contract suite: scope, cross-team denial, no-access roles, named reads and the
  import, helper inheritance, direct tools and files, the policy file deciding, aliases carrying nothing, and
  `spec-guard-check` kept apart from `spec-guard`.
- **§10.3, fails closed:** today's contract suite fails, and never skips, when its MOOT run cannot prove its server
  is scratch. An address from a manifest, an environment variable or a default is not proof. This binds the
  one-scope suite now, before the scopes are built: its MOOT run reached a live MOOT twice on 2026-12-23
  (Coord-shared #3408, Orc #3413).
- **§10.7:** done lines 4 to 6.

## Why
- **One system memory and one per repository** is Bob's shape. Building both stores together, with one suite, keeps
  them from drifting, and building one first would mean fitting the other to it afterwards.
- **Handoffs are kept out of `central`.** A handoff is one seat's working state. Decisions can matter across teams,
  but handoffs can't, and keeping them out means no rule has to guard them there.
- **The central store's backend is set once for the machine.** One team's own pick would split a store that every
  team shares.
- **No team's records move.** A store switch for a team that is running is a separate decision.
- **Access keys on the role, not the name.** A persona or display name can be renamed or shared, so access read from
  one could move with it. The agent key is stable.

## What a user sees
- `codeteam2 decide` and `decisions` take `--scope central`. A seat whose role may not use it is refused with the
  rule named.
- A crew agent (coder, runner or reviewer) has no MOOT tools.
- A seat can read another seat's handoff only when it is the orchestrator, Director or Designer of the same team.
