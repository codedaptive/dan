# INTERFACE

The public surface other zones may use.

## share/claude-hooks/lane_walls.py: what a lane may edit

The one rule for "what may this lane edit". `share/claude-hooks/zone-guard.py` uses it for every edit by a zoned or walled
lane (an unwalled `.` lane is checked only for orchestrator-owned paths, see the guard paragraph below).
`codeteam push-up` uses it too (`walls_refusals` in bin/codeteam, ruling R-3), listing each refused path with its
owner, so the hook and the push give one answer. Import it by path: put
`<CODETEAM_HOME>/share/claude-hooks` on `sys.path` and `import lane_walls` (the folder name has a hyphen, so it is
not a package). Pure stdlib, Python 3.11. Importing it reads no environment and no file.

- `Walls(lane, zone, owns, lanes, zone_docs, orchestrator_owns=())`: a frozen dataclass of one lane's facts. `lanes` is team.json's
  `"lanes"` as is (an entry may lack `owns` or `path`; one that is not a dict is skipped); `zone_docs` is
  `zone/zone-docs.json` (keys starting `_` are comments); `orchestrator_owns` (a tuple, the last field, default `()`, so an existing
  `Walls(...)` construction keeps working) is the manifest's list of paths the orchestrator owns (settled S-8). Methods: `others()` is `[(lane, path or glob)]` that
  other lanes own (their zone folder, unless it is `""` or `"."`, and their `owns`); `walled()` is true for a
  whole-repo lane (zone `"."`) when `others()` is not empty; `orchestrator_owned(rel)` is true when `rel` matches an entry of
  `orchestrator_owns` the way `owns` matches (the folder and what is under it, an exact file, or a glob), or matches one with
  case folded on both sides; `in_area(rel)`; `owns_doc(rel)`.
- `load_walls(*, lane, zone, owns, team_json, codeteam_home, manifest=None) -> Walls`: strips whitespace and `/` from `zone` and
  each `owns` entry (empties dropped), reads `team_json` (a path, or `None`) for the lanes and
  `<codeteam_home>/zone/zone-docs.json`. A team.json that is missing, unreadable, not JSON or without a `"lanes"`
  object gives `{lane: {"path": zone}}` (no other lane's area); a missing, unreadable or non-object zone-docs.json gives `{}`. Call it
  explicitly; nothing runs at import. `manifest` (a path, or `None`) is the team's manifest TOML (`teams/<team>.toml`,
  the path in `CODETEAM_MANIFEST`); it is read with `tomllib`, only inside `load_walls`, for the top-level list
  `orchestrator_owns` (settled S-8), whose entries get the same strip as `owns` (whitespace and `/`, empties
  dropped). `None`, a missing or unreadable file (a folder too), bad TOML, an absent key, or a value that is not a
  list gives `()`: a team whose manifest does not set the key changes nothing. A top-level key must come before the
  first `[[lanes]]` table, or TOML puts it inside that table and it is not seen.
- `refused_by(rel, walls) -> str | None`: `rel` is repo-relative, as git records it. First rule, ahead of every other
  (lockfiles, the lane's own area and `owns`, its own SPEC and INTERFACE, S-7): when `walls.orchestrator_owned(rel)` is
  true it returns `ORCHESTRATOR`, for every lane (zoned, walled or an unwalled `.` lane).
  Otherwise `None` means the lane may edit it: a lockfile anywhere (`Cargo.lock`, `Package.resolved`), a path in `walls.in_area`, or the lane's own SPEC and
  INTERFACE (`walls.owns_doc`). One exception to `in_area` (settled S-7): for a walled lane, `refused_by` does not
  take `in_area`'s word for a file in `docs/reference`, `docs/_public/reference` or `docs/internal/reference` named for another lane, or listed in
  `zone_docs` for another zone; it returns that doc's owner, as below (`in_area` itself still says True). Zoned lanes
  and an unwalled `.` lane are unchanged. Otherwise it returns the owner, so push-up can
  list each refused path with its owner: for a file in one of those three folders whose name `zone_docs` lists, the lane whose
  zone `zone_docs` names (`ORCHESTRATOR` when no lane has that zone); for one carrying a lane's zone name, that
  lane; else the first lane in team.json order whose area (zone folder and `owns`) matches,
  else the same match with case folded, else `ORCHESTRATOR` (no lane owns it). A walled lane is never its own
  owner. The guard needs only `None` against not `None`.
- Constants: `ORCHESTRATOR` (`"orchestrator"`), `LOCKFILES`, `OWNED_DOC_DIRS`
  (`("docs/reference", "docs/_public/reference", "docs/internal/reference")`): the folders where a zone's SPEC and
  INTERFACE and their copies live, named for the zone.

The guard (`zone-guard.py`) builds its `Walls` through `load_walls` and passes `manifest=manifest()`, which is
`CODETEAM_MANIFEST` when set (both launchers export it), else `<codeteam home>/teams/<team>.toml`. Its `holds_zone`
(staging a folder that holds the zone or its docs is fine) treats `docs`, each `OWNED_DOC_DIRS` folder and their
parents (`docs/_public`, `docs/internal`) alike.

For an unwalled whole-repo lane (zone `"."`, no other lane's area in team.json) the pretool hook also runs when the
manifest's top-level `orchestrator_owns` is non-empty, and for that lane it refuses two kinds of change to a path
`walls.orchestrator_owned` matches, inside the lane's own worktrees under `~/devlop` or `~/dev_docs` (the folders the guard guards for every lane).
The first is a write: Edit, Write, MultiEdit, NotebookEdit, and the shell writes the guard parses (redirects, `tee`, `sed`
or `perl -i`, `cp`, `mv`, `rsync`, `install`, `ln`, `ditto`, `rm`, `rmdir`, `touch`, `truncate`, `unlink`, `patch`). The
second is `git add`, `git rm` and `git mv` (for `git mv`, the source and the destination are both judged). The housekeeping exceptions of any lane (classify's "own" rules, listed under
"Not in it" below) apply to both. For the git commands, the guard skips the pathspecs it skips for every lane: `.`, `:/`,
`-A`, `:`-magic pathspecs, `$`-paths, a relative path after a `cd $VAR` (the folder is unknown), and folders that hold the zone or its docs (the repo root, `docs`, the reference
folders and their parents). `git restore`, `git checkout`, `git commit`, `git push` and other subcommands are not checked
for that lane, and the R-1 scratch-clone refusal does not apply to it. Push-up's walls check still refuses a push that
changes such a path. Nothing else is refused for that lane: no zone fence, no test-route, make or build refusal. The
refusal names the orchestrator (`Orc-<Product>`) and the manifest's `orchestrator_owns`. A manifest without the key makes
the pretool hook return early for such a lane. Zoned and walled lanes are unchanged.

Case: paths match exactly (`V2/x` is not inside `v2`, and a glob is matched with `fnmatchcase`). Case is folded
only to refuse more: a walled lane's `in_area` refuses a case-only match of another lane's area, and `refused_by`
names an owner for a case-only match. A zoned lane (zone not `"."`) never has `V2/x` in its area, and `refused_by`
may name the lane itself for such a path. A whole-repo lane with no other lane's area owns every path.

Not in it, and still the guard's alone (classify's "own" rules): the lane's scratchpad and ledger, `/.claude/`
and `.claude/`, `.ledger.md`, `cargo-target*`, `.test-record-*.json`, a path outside any worktree, and an untracked
file at a worktree's top (one that matches no tracked top entry even with case ignored). They are worktree
housekeeping, not what a push may change. Nor does it say what a push may change: it answers only who owns a path.

## bin/zone-tool ledger: the ledger files are git-excluded

Every `zone-tool ledger` write (add, stage, close, first) makes sure the repo's shared `info/exclude` holds
`/.ledger.md` and `/.ledger-closed`. That file is the common dir's (`git rev-parse --git-path info/exclude`), which
every worktree reads. It appends only missing lines and never rewrites others. A failure to write it is a warning,
not a failed ledger write. So `git add -A` never stages the ledger files, and push-up never refuses them. A file
already tracked stays tracked. `zone-tool`'s test-record hash skips both files.

## Holder records in the compile-slot files and the warm lock

A holder writes one JSON object on one line, ending in a newline, over the lock file's contents (truncate, then write),
right after it takes the lock:
`{"pid": int, "team": str|null, "session": str|null, "worktree": str|null, "tool": str, "since": int}`.
`since` is epoch seconds. `team` is the first `team-<x>` folder in the worktree's path, else null. `session` is
`CODETEAM_SESSION`, else null (an empty value counts as null).

- Compile slot `run/slots/slotN` (or `$CODETEAM_SLOT_DIR/slotN`): `bin/codeteam-slot` writes it through the slot's own fd
  once a gated command has a slot, before it execs the tool. `pid` is the tool's, since execv keeps the pid. `tool` is the
  wrapped tool's name (swift, cargo, xcodebuild). `worktree` is `git rev-parse --show-toplevel` of the build's folder,
  looked up before the command queues for a slot; null when that fails. Ungated calls and nested calls
  (`CODETEAM_SLOT_HELD`) take no slot and write nothing.
- Warm lock `<git dir>/codeteam-warm.lock`: `share/claude-hooks/worktree-create.py` writes it through the held lock fd once
  the detached warm has started. `pid` is the detached warm's (the `python -c` wrapper that runs `make warm`), `tool` is
  `"warm"`, `worktree` is the new worktree.

Best effort: any error building or writing a record is swallowed, and the build or warm goes on as it would without it.
The one added wait is the slot writer's git lookup, capped at 2 s, which runs before the command queues, so never while
it holds a slot. Nothing clears a record, so it outlives its holder. The flock stays the only truth for builders: `wait_for_warm` and
`take_slot` never read the contents. A reader counts a record only while its `pid` is alive. The write is not atomic, so
a reader can see an empty file or the previous holder's record for a moment; an empty, old-format or unreadable file
means unknown. Readers never take, test or release either lock (settled S-15).

Tests: `zone/tests/slot-record.sh`, `zone/tests/warm-lock-record.sh`.
