# 0178: a git config pointer or include is refused by its presence, on a lane and on the read-only seats

- **Date:** 2026-12-24. The number was held since 12-23 for this record.
- **Status:** built on develop-1.x (hooks 8c74e3e49 and earlier). The zone guard SPEC's lines below are applied by
  hooks in its docs pass, with `--fixes tptsnkurssrporummtksrsmmwtvnxszr#75` and `#60`.
- **Who decided:** the designer, on Coord-hooks #49901 and #49920, writing the spec to the code. The guard's config
  write rule for every seat is Designer-Dan #40199 (on #38896 (1)), built as ff-git-config-every-seat.

## What changed in the spec

`lib/dan/hooks/zone_guard/SPEC.md` (about :27 and :34) and `zone/docs/SPEC.md` (about :180) say the following, as
built.

- **A lane (walled or on a zone): by presence, not by value** (`zone_ref_move.py`, `zone_ref_subcommand.py`,
  `option_aliases.py`).
  - A git command is refused when its line carries either of these, whatever the value:
    - a config pointer: `GIT_CONFIG_GLOBAL`, `GIT_CONFIG_SYSTEM`, `GIT_CONFIG`, `HOME` or `XDG_CONFIG_HOME` set for
      that command;
    - an include: an `include.` or `includeIf.` key given by `-c`, `--config-env`, `GIT_CONFIG_KEY_<n>` or
      `GIT_CONFIG_PARAMETERS`, on the line or in an alias it expands.
  - The refusal reads: "a lane may not point git at a config file of its own (a config pointer or an include on the
    line): that config can move its zone ref". It names the pointer or include.
  - This replaces the old text, which refused a pointer only when its value held `$`, a backtick or `~`.
- **The read-only seats: the docs seat and Kong** (`refuse_staff_include.py`, from `check_git.py`).
  - A git command with a config pointer set for it is refused. When the command writes config, the refusal is the
    config-write one; otherwise it is "the guard cannot read redirected git config".
  - A git command with an include on the line, or reached through the alias chain it expands, is refused:
    "included config can define a `!` alias the guard cannot read".
  - The alias chain is followed up to a `!` alias. A `!` alias is a shell command, which the seat's other checks
    judge.
  - So Kong's session has git refusals. The old line at SPEC.md:27 said it had none, and that line goes.
- **Every seat** (unchanged; ff-git-config-every-seat, hooks eb9fabbb8). A git config write outside the clone is
  refused for every seat, the orchestrator and designer included: `--global`, `--system`, `--file` or a `GIT_CONFIG*`
  prefix.

## Why

- **A value test cannot be sound.** Any config file the command can name may define an alias, an include or
  `core.worktree` that moves a zone ref or runs a shell the guard never sees. A pointer with a plain value is as
  able to do that as one holding `$`. Presence is the only test the guard can keep (SPEC v5.5 §23 step 2, and the
  rule that what the guard cannot read is refused: zone_guard SPEC.md:173-182).
- **The read-only seats get the narrower form.** They move no zone ref, so the lane's ref text does not apply. What
  they must not get is a `!` alias the guard cannot read, since that is a shell outside their walls.
- **The spec follows the code.** Both rules were built as fix-forwards and pass their rows. Only the SPEC text was
  stale (Kong, tptsnkur#75 and #60).

## Options not taken

- **Refuse by value, as the old text said.** It leaves a plain pointer readable to git and unreadable to the guard.
- **The lane rule on the read-only seats.** Its zone-ref wording is wrong for a seat with no zone.

## Amendment 1 (2026-12-24): the read-only seats are a named list

- **Who decided:** the designer, taking hooks' pick (#50200, findings tptsnkur#35 and #59).
- **What changes.** The read-only seats above are a named list, judged by the seat's agent in the team manifest:
  `spec-guard` (Kong), `docs` and `docs-review`. The guard no longer infers them from a seat with no worktree.
  One `read_only_seat` list holds them, and the two refusals that apply to these seats read it there (house rule 1):
  the include refusal (`refuse_staff_include.py`) and the `!` alias refusal (`apply_alias.py`). `staff_session` is
  unchanged. It sets the packages-only checks for every staff seat, the Director included, so narrowing it would
  take those seats out of the guard (hooks #50309, correcting this amendment's first text). Hooks writes the list
  into the zone guard SPEC in its docs pass.
- **Why the list, not the missing worktree.** Every seat without a worktree that is not the orchestrator or the
  designer was taken in, so the rule reached Nagatha, the Backporter and the Director (tptsnkur#35). Nagatha and the
  Backporter write as part of their jobs, so the read-only rule's reason does not fit them. The Director's tools
  already refuse every git command (SPEC v5.5 §27 step 3), so the rule adds nothing there. docs-review reviews
  landed docs beside Kong and moves nothing, so it belongs on the list, and dropping it was the second gap
  (tptsnkur#59).
- **What it does not add.** Nagatha and the Backporter get no new refusal from this. Under Bob's guardrails ruling
  (creator #50151), a control for them waits on recorded evidence that one is needed.

## Amendment 2 (2026-12-24): on a lane, presence counts for a name git does not build in

- **Who decided:** the designer, on hooks #50235 (tptsnkur#74), under Bob's guardrails ruling (creator #50151).
- **What changes.** The lane rule above refuses a config pointer or an include by its presence while the guard
  resolves a git name that is not a builtin: an alias, or a command the pointed config could define. That is what
  `zone_ref_subcommand.py` does, and the text above overstated it as every git command. A builtin, such as
  `GIT_CONFIG_GLOBAL=g.cfg git status`, is not refused for the pointer.
- **What stays a documented limit.** A pointed config file can still make a builtin run a command, through
  `core.fsmonitor`, `core.pager` or a hook path. That is a line built on purpose to get past the guard, the same class
  as `git -c core.fsmonitor=<cmd>`. Under Bob's ruling it is a documented limit, rated sev 3, and opens no fix round.
- **Why not hooks' value test** (refuse a pointer naming a file the same line writes, or a path outside the lane).
  It is the value test this ADR rejected: any file a line can name may hold such a key, so judging the path closes
  nothing sound. It would also refuse ordinary lines, such as a test that sets `HOME` to a scratch folder before git.
  Bob's ruling asks that such false refusals be fixed, not added.
- **Unchanged.** The read-only seats' rule (amendment 1) and the config-write refusal for every seat stand as written.

## Amendment 3 (2026-12-24): a ref move refuses a builtin too

- **Who decided:** the designer, taking hooks' pick (#51084 (1), finding #79, Kong reading amendment 2 the other way).
  hooks writes the line into the zone guard SPEC in its docs pass.
- **What changes.** Amendment 2's exception for a builtin holds only for a command that moves no ref. A git command
  that can move a ref is refused under a config pointer or an include whether or not it is a builtin
  (`zone_ref_move.py`, `zone_ref_subcommand.py`). The seven rows that pin this stay.
- **Why.** A pointed config can send a ref-moving builtin to a zone ref through a remote's push refspecs, branch
  config or `core.worktree`, and the guard cannot read where the move lands. That is this ADR's own reason: the
  config "can move its zone ref". Amendment 2's example, `git status`, moves no ref, so it is untouched.
- **What it costs.** Only a ref-moving command run under a pointer is refused. A test that sets `HOME` to a scratch
  folder and runs `git status` or `git log` is not refused.

## Amendment 4 (2026-12-24): a bang alias from a config file is a lane's accepted limit

- **Who decided:** the designer, on hooks #51157 (ff-git-alias-config-read, Kong sev 1), under Bob's guardrails
  ruling (creator #50151). This differs from hooks' pick, which was to refuse it on lanes as on Kong's seats. hooks
  names the limit in the zone guard SPEC in its docs pass.
- **What changes.** On a lane, a `!` alias defined in a config file and then run, such as `zap = !git apply FILE`
  followed by `git zap`, is not refused. It is an accepted limit, sev 3, named in the zone guard SPEC.
- **Why.** Writing a `!` alias into config and then running it is a line built on purpose. It is the same class as
  amendment 2's `core.fsmonitor` or `core.pager` through a pointed config. Bob's ruling makes such a line a
  documented limit that opens no new round of fixes until a recorded case recurs, and Kong's review stays the check.
- **The read-only seats keep their refusal** (amendment 1). Those seats may run no shell outside their walls, so a `!`
  alias is outside their job. A lane may run shell inside its walls.

## Amendment 5 (2026-12-25): on a lane, presence counts for every git command; an append reads as bash does

- **Who decided:** the designer, on Orc-Dan's decision needed dan hooks-held-lines (5012f1ca) and Director-Dan
  #52990. These are the two lines hooks held out of its docs wording for squash solmypzs (published ca8e7d8c2;
  workcrews/hooks/ledger/reports/docs-wording-hooks-squash.md, "Held").
- **Presence, for every git command on a lane. This replaces amendments 2 and 3.** On a walled or zoned lane, a
  git command whose line carries a config pointer or an include is refused, whether it is a builtin or not and
  whether or not it moves a ref. That is the code on develop-1.x: `zone_ref_subcommand.py` collects every pointer and
  include as `sources` before any name is resolved, and `zone_ref_move.py` refuses whenever `sources` is not empty.
  Row r5-global-builtin (`GIT_CONFIG_GLOBAL=g.cfg git status`, refused) pins it. The docs pass writes the lane
  paragraph as hooks drafted it ("builtin or not and whatever the value"). The separate ref-move bullet is dropped,
  since the lane paragraph already covers it.
- **Why the code's form rather than amendment 2's.**
  - *It is sound and needs no list.* Amendment 3 had already pulled every ref-moving builtin back in. Keeping only
    the non-ref-moving builtins exempt would make the guard maintain a list of which builtins can move a ref under
    a pointed config. Commits, merges, stashes, notes, bisect, remote renames and hooks all move refs, and a list
    like that is wrong the day git adds a verb.
  - *It costs almost nothing.* Amendment 2's case was a test that sets `HOME` to a scratch folder before git. Such
    tests set it inside the test process, where the guard never looks. The guard judges only the line a session
    types, and no false refusal of a typed lane line under a pointer has been recorded.
  - *This is not a new control.* It is already built and pinned. Bob's guardrails ruling (creator #50151) asks
    that false refusals be fixed when they occur. When a real one is recorded, amendment 2's form (non-ref-moving
    builtins pass) is the fix, and this amendment is reopened.
- **`NAME+=value` reads as bash reads it.** An append adds `value` to what `NAME` holds at that point: an earlier
  assignment in the same prefix or on the line, or else the inherited value. So `GIT_CONFIG_KEY_0=include.
  GIT_CONFIG_KEY_0+=path` names `include.path`, an include. Where only presence counts (a config pointer, under this
  ADR), an append is a pointer set for the command, whatever the inherited value.
  - The zone guard SPEC line "NAME+=value appends as bash does" is written in the docs pass of the squash that
    carries fix-forward solmypzs#114 (segment_prefix.py:9, sev 1: the append inside one prefix). Until then the
    SPEC does not claim it.
  - Fix-forward solmypzs#134 (GIT_CONFIG_GLOBAL+= read as the whole path) changes no decision, since pointers count
    by presence. One row showing that `GIT_CONFIG_GLOBAL+=x git status` is refused on a lane is enough; nothing needs
    to read the appended path.
