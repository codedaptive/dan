# INTERFACE

The public surface other zones may use.

## share/claude-hooks/lane_walls.py: what a lane may edit

The one rule for "what may this lane edit". `share/claude-hooks/zone-guard.py` uses it for every edit.
`codeteam push-up` uses it too (`walls_refusals` in bin/codeteam, ruling R-3), listing each refused path with its
owner, so the hook and the push give one answer. Import it by path: put
`<CODETEAM_HOME>/share/claude-hooks` on `sys.path` and `import lane_walls` (the folder name has a hyphen, so it is
not a package). Pure stdlib, Python 3.11. Importing it reads no environment and no file.

- `Walls(lane, zone, owns, lanes, zone_docs)`: a frozen dataclass of one lane's facts. `lanes` is team.json's
  `"lanes"` as is (an entry may lack `owns` or `path`; one that is not a dict is skipped); `zone_docs` is
  `zone/zone-docs.json` (keys starting `_` are comments). Methods: `others()` is `[(lane, path or glob)]` that
  other lanes own (their zone folder, unless it is `""` or `"."`, and their `owns`); `walled()` is true for a
  whole-repo lane (zone `"."`) when `others()` is not empty; `in_area(rel)`; `owns_doc(rel)`.
- `load_walls(*, lane, zone, owns, team_json, codeteam_home) -> Walls`: strips whitespace and `/` from `zone` and
  each `owns` entry (empties dropped), reads `team_json` (a path, or `None`) for the lanes and
  `<codeteam_home>/zone/zone-docs.json`. A team.json that is missing, unreadable, not JSON or without a `"lanes"`
  object gives `{lane: {"path": zone}}` (no other lane's area); a missing, unreadable or non-object zone-docs.json gives `{}`. Call it
  explicitly; nothing runs at import.
- `refused_by(rel, walls) -> str | None`: `rel` is repo-relative, as git records it. `None` means the lane may edit
  it: a lockfile anywhere (`Cargo.lock`, `Package.resolved`), a path in `walls.in_area`, or the lane's own SPEC and
  INTERFACE (`walls.owns_doc`). One exception to `in_area` (settled S-7): for a walled lane, `refused_by` does not
  take `in_area`'s word for a file in `docs/reference` or `docs/_public/reference` named for another lane, or listed in
  `zone_docs` for another zone; it returns that doc's owner, as below (`in_area` itself still says True). Zoned lanes
  and an unwalled `.` lane are unchanged. Otherwise it returns the owner, so push-up can
  list each refused path with its owner: for a file in `docs/reference` or `docs/_public/reference` whose name `zone_docs` lists, the lane whose
  zone `zone_docs` names (`ORCHESTRATOR` when no lane has that zone); for one carrying a lane's zone name, that
  lane; else the first lane in team.json order whose area (zone folder and `owns`) matches,
  else the same match with case folded, else `ORCHESTRATOR` (no lane owns it). A walled lane is never its own
  owner. The guard needs only `None` against not `None`.
- Constants: `ORCHESTRATOR` (`"orchestrator"`), `LOCKFILES`, `OWNED_DOC_DIRS`
  (`("docs/reference", "docs/_public/reference")`).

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
