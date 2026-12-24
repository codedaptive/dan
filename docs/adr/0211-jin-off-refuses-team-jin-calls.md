# 0211: on a `jin = 0` team, a team Jin call is refused before it runs

- **Date:** 2026-12-23
- **Status:** accepted, not built
- **Who decided:** creator asked for it (#47000) on confirmed runs. The designer wrote the spec lines and named the
  owners and the tests.

## What changed in the spec

- **SPEC v5.5 §1, "The key",** gains "The off switch refuses a team Jin call". On a `jin = 0` team, a `ccjin` call in
  one of the team's trees is refused in two places:
  - by the zone guard, wrapped routes included;
  - by `codeteam-slot`, before admission, with exit 2 and its `ccdan slot: ` line, no job and no fallback.
- **What still runs:** the info forms, isolated tests of Jin itself in a repository outside the team's trees, and
  every `jin = 2` team.
- **`zone/docs/SPEC.md`** (the ccjin team section) and **`zone/docs/build-queue.md`** (ahead of the held-slot rule)
  say the same.

## Why

- **The switch was only a convention.** §1 already said that on a `jin = 0` team "no step calls ccjin". Nothing
  refused a seat that called it anyway. Creator confirmed three such runs, all through the queue with fallback false:
  - Tao on alpha, job 20261223-202635-f6bd2f, 546 tests;
  - Moot on omega, job 200453-6bd014, 23 tests;
  - Moot on omega, job 200643-00dbfe, answered by a receipt.

  Global rule 16 has been corrected. But a rule a seat can miss is not a switch.
- **Two places, one predicate.** The guard sees each command a seat types, including the wrapped forms it already
  unwraps. Slot admission sees every process that reaches `ccjin` through the PATH shim, scripts included. Neither
  covers the other's route. Both read the one switch reader in shared, so the decision is not written twice (house
  design rule 1).
- **Jin's own tests stay.** Jin's product tests, and a `ccjin` call against a fixture repository outside the team's
  trees, are not team proofs, so the switch leaves them alone.

## Owners and regression cases

- **hooks (zone guard).**
  - A subagent's `ccjin prove --level zut` on a `jin = 0` team is refused and names `make zone-test-one`.
  - These wrapped forms are refused the same way: `codeteam-slot ccjin prove`, an absolute `~/.local/bin/ccjin prove`,
    `env X=1 ccjin prove`, `bash -c "ccjin prove"`, `xargs ccjin prove` and `parallel`.
  - `ccjin --version` and `ccjin --help` run.
  - `ccjin prove` on a `jin = 2` team is unchanged.
  - A `ccjin` call with its working tree in a repository under `$TMPDIR` runs.
- **buildq (slot admission).**
  - `codeteam-slot ccjin prove` in a `jin = 0` team tree exits 2 with one `ccdan slot: ` line and writes no job file.
  - The same holds with `CODETEAM_SLOT_HELD=1` set.
  - The info forms run.
  - A `jin = 2` team's prove is admitted.
  - A call in a repository outside the team's trees is admitted.
- **shared.** The one predicate, a `jin = 0` team tree, is read from `dan.manifest.landing`, with a contract row for
  each of its callers.

## Options not taken

- **The guard alone.** A script, or a `make` target that runs `ccjin`, never passes through the guard.
- **Admission alone.** A call to the real `ccjin` by absolute path never reaches the shim.

## Amendment 1 (2026-12-23): what is refused, and where the switch is read (creator #47016)

- **Only proof and test selection are refused:** `prove`, `run` and `tests-for`. Jin's diagnostic commands still
  run: the info forms, `show`, `status`, `checks` and `proven`. They read and select nothing to run. This is narrower
  than the first text, which refused every `ccjin` command but the info forms. The hooks order already keeps `show`.
- **One source of truth:** the manifest named by `CODETEAM_MANIFEST` (`CCDAN_MANIFEST` after the cutover), read
  through the one `land.jin` resolver. No second, separately settable key exists.
  - **Runtime** carries the manifest variable into every session and queued job that lacks it. Buildq could not
    otherwise see the switch (Coord-buildq, 20:38).
- **Both routes to Jin:** the checkout's `bin/ccjin` wrapper and the real `ccjin` binary are covered.
- **Slot admission refuses an inherited or held ticket's call too,** and creates no ticket.

Extra regression rows:
- `ccjin show` and `ccjin status` run on a `jin = 0` team;
- `ccjin tests-for` is refused;
- `bin/ccjin prove` and the real `ccjin prove` are both refused;
- a refused admission leaves no job file and no ticket;
- a job missing the manifest variable gets it from runtime before it can call Jin.

## Amendment 2 (2026-12-23): both names, and a call with no manifest (Coord-buildq #47063)

- **Both program names.** Creator asked for both binary names to be checked (#47016). Buildq's preflight found only
  `ccjin` in the code. Only docs name `cjin`: `AI_START_HERE.md:50-51` and `CONTRIBUTING.md:47-48`, which are Orc's
  to correct. So the zone guard judges `cjin` as it judges `ccjin`, and a future or aliased `cjin` cannot slip past.
  Slot admission sees only `ccjin`, which is the one name routed through `bin/ccjin` and `codeteam-slot`.
- **No manifest, no refusal at admission.** Buildq refuses only when a readable manifest sets `land.jin = 0`
  explicitly. The reader answers "not a Jin team" for an empty manifest. If an unreadable manifest counted as off,
  admission would refuse every call that lacks the context, `jin = 2` teams included. Runtime carries the manifest
  variable into every session and job (amendment 1), so a call with no context is a gap to close there, not a
  reason to refuse.

Extra regression rows:
- hooks: `cjin prove` is refused on a `jin = 0` team;
- buildq: a `ccjin prove` with no `CODETEAM_MANIFEST`, or an unreadable one, is admitted as today.

## Amendment 3 (2026-12-23): the two resolver answers are named in the spec (Orc-Dan #47469, shared's Kong #47452)

SPEC v5.5 §1 "One source of truth" now names the two functions the intent of amendments 1 and 2 was built as, so
that a reviewer can read them from the spec:
- `dan.manifest.landing.jin_explicitly_off(team)`, true only for a `[land]` table whose `jin` is the integer 0 (on
  develop-1.x in 0e6584d4c);
- `jin_off_team_tree(team, folder, team_root)`, true only when Jin is explicitly off and the folder is the team root
  or lies under it, read lexically, and false for a missing, empty or non-string path (shared 35d706dfc).

Both are pure, and neither raises. The zone guard and slot admission call `jin_off_team_tree` and keep no copy of it
(house design rule 1). Nothing in the behaviour changes.

## Amendment 4 (2026-12-23): the team root, and a root that cannot be expanded (buildq #47604, Kong on 8f86b8ce4)

- **One team root.** The team tree is under `landing_root`'s answer: `worktree_root`, or `~/devlop/team-<manifest
  stem>` when that is absent or empty. Land, the watchdog and slot admission use it. The zone guard used
  `session_root`, whose default and empty-value reading differ, so the two could disagree on one folder. Hooks moves
  to `landing_root` as a fix-forward.
- **An unexpandable root admits, with a fault line.** Buildq picked admit, and Kong preferred refuse. Admission
  cannot tell whether the call is in a team tree. Refusing would also refuse isolated Jin tests run outside the
  team's trees, which carry the manifest variable from the seat that runs them. Amendment 2 already settled the
  same question for an unreadable manifest: admit. `jin_off_team_tree` returns false for a missing root, as built.
  What admitting lacked was visibility, so admission now writes `jin-off-root-unknown` (§28 step 5) naming the
  manifest and the root, and creator fixes the setup. The zone guard still judges seat calls.

## Amendment 5 (2026-12-24): the info forms, and the fault's tool name (Coord-buildq #48184)

Buildq's jin-off-root-unknown (4943de526) met three gaps in §1, and all three of its picks are taken.

- **`-h` is listed** beside `--help`. The code already accepted it, and it prints help as `--help` does.
- **An info flag on a refused command is admitted.** `ccjin prove --version` on a `jin = 0` tree was refused
  before and is admitted now. With `--help`, `-h`, `--version` or `-V`, `prove`, `run` and `tests-for` print and
  run nothing, so no proof slips past the off switch. The set is kept once, and the guard and admission both read
  it (house design rule 1), so the two refusals cannot disagree about it.
- **The fault names tool `ccdan`.** The record named `ccdan slot`, which `dan.failures.tool_owner` does not map, so
  the owner alert never routed. `ccdan` is mapped.
