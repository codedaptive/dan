# Repo layout: each repository declares where things may live

Designer-Dan2x, 2026-12-23. Bob's order, through creator (#2354, #2356): moot's lanes put files and folders where
they don't belong, and Bob cleaned them up by hand. Dan 2.x builds this first; Dan 1.x copies it once 2.x has it.
The record of why is ADR 2010.

## 1. What it is

A repository declares its allowed layout in one file. Dan refuses any change that adds a file outside it, at every
step where a change can enter the repository, and patrol reports what is already outside it.

- **The walls** say who may change a path (SPEC v5.5 §18, §20; `owns`, `orchestrator_owns`, `lane_shared`).
- **The layout** says whether that path may exist at all, whoever writes it.

A path a change adds must pass both. Neither one widens the other. A lane that owns `lib/dan/runtime` still cannot
put `notes.txt` there unless the layout allows it, and a path the layout allows is still refused to a lane that
doesn't own it.

## 2. The layout file

- **Where:** `layout.toml` at the repository's root. One file, one source of truth. It travels with the branch, so
  every folder checks against its own working tree's `layout.toml` (hooks #3196). For a lane's folder that is the
  layout of the commit it was cut from, or of the commit a rebase moved it onto, since no lane can change the file
  (hooks #4796). For an orc request that changes it, it is the request's new layout (§3).
- **Who changes it:** only the orc zone, as a workshop file. Dan treats `layout.toml` as a workshop file on every
  team, as it treats the manifest's `workshop_files`, so the guard refuses it to every floor seat, the orchestrator
  included, and only the designer writes it, in an orc request (hooks #4796). Listing it in `orchestrator_owns`
  keeps lanes out of it; it does not let the orchestrator write it. Nobody needs to list it in `workshop_files`. A layout change is the designer's, or Bob's, and reaches the repository in an orc
  squash that Kong reviews. A lane never changes the layout as a side effect of its work. A lane that needs a new
  place asks the orchestrator, who brings it to the designer.
  - **The docs seat may not write it either.** Its leave to write other workshop files (the spec files it brings in
    line, SPEC v5.5 §26) does not cover the layout, which is not documentation. A docs file that needs a new place
    goes to the designer like any other.
  - **The guard protects only a file that exists** (hooks #3196). A shell command whose target the guard cannot
    resolve, and that could delete or overwrite a file, is refused when the team has a workshop file to lose: a
    `layout.toml`, or an entry in `workshop_files`. On a team with neither, there is nothing to protect, and the
    guard does not refuse for this reason. This is the narrower gate, and it changes no refusal on a team with
    neither.
- **No file:** a repository with no `layout.toml` is not checked. Patrol reports it once a day as "no layout
  declared" until it has one.

### 2.1 What it holds

```toml
top = ["bin", "lib", "docs", "tests", "zone", "share", "Makefile", "README.md", ".gitignore", "layout.toml"]

[[root]]
path = "lib/dan/*"
sources = ["*.py", "**/*.py"]
tests = ["test_*.py", "**/test_*.py"]
docs = ["SPEC.md", "README.md", "CONDITIONS.md"]

[[root]]
path = "tests"
tests = ["**/*.py", "**/golden/*.json"]
data = ["**/fixtures/**"]

[[root]]
path = "."
docs = ["*.md"]
scripts = ["Makefile"]
output = ["scratchpad/**", "**/__pycache__/**"]
```

- **`top`:** every entry allowed at the repository's top level, files and folders by name. Any other top-level entry
  is outside the layout. A file at the top level that `top` names is inside the layout on its own, with no glob. A
  folder `top` names only lets the folder exist: the files in it go by their root's globs, as below.
  - **`top` alone decides a top-level file.** No root's glob reaches one: a root `.` with `*` among its globs
    neither admits a top-level file that `top` doesn't name, nor is needed for one it does. Inside a root, `*`
    matches only files directly in that root, never one in a folder below it (Orc-Dan2x #2817, from shared's
    `place.py`).
- **`[[root]]`:** a place and what may live in it. `path` is a glob naming one or more folders; each folder it matches
  is a root. The other keys are kinds: `sources`, `tests`, `docs`, `scripts`, `data` and `output`. Each holds globs
  for the files of that kind, relative to the root.
- **Globs** follow git's glob pathspec (`:(glob)`): `*` matches within one folder, `**` matches any depth.
- **Which root a file belongs to:** the deepest root that contains it. The root `.` holds whatever no deeper root
  does. A file belongs to exactly one root, and it is inside the layout when it matches any kind's glob in that root.
  It does not fall back to a shallower root.
- **`output`** names where build and scratch output may go. Every `output` path must be ignored by git. A file under
  an `output` glob is never committed (§3).
- The kinds are names for people: the checker only asks whether a glob matches. They make a refusal readable
  ("tests may go in: test_*.py, **/test_*.py").

## 3. Where Dan checks it

Dan checks the paths a change **adds**, including the new path of a move. A change that edits or deletes a file
already outside the layout passes. That file is drift (§4), and cleaning it up must never be blocked. A path git
ignores is never checked at these steps.

| Step | Who checks | What is refused |
|---|---|---|
| A write in a folder | the zone guard, before Write, Edit, MultiEdit or NotebookEdit creates a file, and after each Bash call (the after-call write check that already enforces the walls) | A new file outside the layout. Before a tool call: refused. After a Bash call: a new file is quarantined and removed, as for a path outside the walls. |
| Before the join (G1, G3) | `tool-check` in the request folder; the join refuses a request without a passing record, as today | A file the request adds outside the layout, and any file committed under an `output` glob. |
| The squash (G4) | the zone coordinator's checks on the zone's squash | The same, on the squash. |
| Land (G6) | the landing gates, on each squash in the batch | The same, against integration's `layout.toml`, so a squash cut before a layout change is checked against the layout it lands into. |

- **A refusal names the path, the rule it broke and the allowed places.** For a file under a root, that is the root
  and its kinds with their globs. For a new top-level entry, that is the `top` list.
- **Generated files and receipts** (SPEC v5.5 §18) get no exception: a generated file must lie inside the layout
  too. Crossing the walls is one question; existing in the tree is another.
- **Staff sessions** (the designer, the docs seat and the guard) get no write-time layout check, since the zone
  guard gives them only staff checks. Their requests are checked at `tool-check` before the join, like any other, so
  nothing they add outside the layout enters the repository (hooks #4796).
- **A request that changes `layout.toml`** is checked against its own new layout. Only an orc request can change it
  (§2), and Kong reviews it.
- **Ccwuji's own `save`** is Wuji's tool and is not changed. Dan checks at the write, before the join and at the
  gates.

## 4. Drift

- **Patrol reports drift once a day per team**, to the team's orchestrator, as one report in the orc's ledger
  `reports/layout-drift.md`, replaced whole. Patrol sends no message when the report is empty.
- **Drift is:**
  - a tracked file on `develop-2.x` (the team's base) outside the layout;
  - an untracked file or folder in a zone folder that git doesn't ignore and that lies outside the layout. A zone
    folder is each lane's folder under the team's `<root>/zwt`, whatever the lane's `path` (on dan-2x every lane's
    `path` is `.`);
  - an entry in the manifest's `owns`, `orchestrator_owns` or `lane_shared` that the layout has no place for, so a
    lane owns a place where no file may live.
    - An entry is a file, a folder or a glob (`lib/dan/patrol`, `lib/dan/team/agent_*`), not only a file. It has a
      place when its first part is in `top` and either it has only that one part, or some root's `path` matches the
      entry or one of its parents.
    - The check asks only whether the entry lies under the layout. It does not ask whether a root's kinds would let
      a file live there, so an entry under a root with no matching glob is not drift on this count. Its files are
      judged one by one, as tracked files are.
    - Shared supplies `has_place(layout, entry)` in `lib/dan/layout/`, beside `place`, for land's and loop's drift
      checks (Orc-Dan2x #2892, from Coord-loop #2875). The repository root `.` is a parent candidate; an entry with
      no first path part has no place.
- **What the orchestrator does with it:** drift on the base is fixed by a planned conversion order in the owning
  zone (house design rule, "Existing code"), or the layout changes through the designer. Drift is never a reason to
  stop work.
- **`codeteam-land <manifest> layout [--all]`** prints the drift for the base, or with `--all` for every zone folder
  too. Patrol runs it. It exits 0 with nothing to report, and 1 when there is drift.

## 5. Where the code lives

House design rule 1: the lowest kit that covers every caller.

- **The reading and matching:** a pure package, `lib/dan/layout/` (kind `pure`), in shared's walls. It reads a
  layout file's text into a plain record, whose type is in `lib/dan/model/`, and answers one question: is this path
  inside, and if not, which rule and which allowed places. It reads no file and runs no git: callers pass the text
  and the paths. `parse_layout(text)` returns a `Layout` and raises `LayoutError` for invalid TOML, wrong types or
  unknown keys. `place(layout, path)` returns a `Placement` with `inside`, the broken `rule`, the deepest `root`,
  its `allowed` kinds and globs, and `output`. Entries matching the same root combine their kinds in file order;
  `output` is true if an output glob of any containing root matches, even when a deeper root governs placement.
- **Built so far:** the pure reader and matcher and the landing checks at `tool-check`, squash and landing have
  landed. `codeteam-land layout` reports tracked-file drift on the base, and `--all` also checks untracked files in
  zone folders. The command does not yet report manifest entries without a layout place; the guard and patrol are
  separate callers.
- **The callers:** land (G1 through `tool-check`, G4, G6, and the `layout` verb), hooks (the zone guard's write and
  after-call checks) and loop (patrol's daily drift report). Each reads the file through its own `Files` port and
  lists paths through its own git port.
- **Unit tests (ZUTs) for the matcher's rules:** the deepest root, no fallback, `top`, the glob forms and `output`,
  in `tests/unit/test_dan_layout_rules.py`. The matcher is pure code with one implementation and no interface, so it
  has no fake and no contract suite.

## 6. Done

1. `layout.toml` is read and matched by the one pure package, and every caller uses it.
2. The zone guard refuses a new file outside the layout, before a tool call and after a Bash call.
3. G1, G4 and G6 refuse a change that adds a file outside the layout, naming the allowed places.
4. Patrol writes the drift report, and `codeteam-land layout` prints it.
5. dan-2x has its own `layout.toml`, written by the designer from the current tree, and the report on `develop-2.x`
   is empty or each line has a conversion order. Work reports are excluded from the layout because work products
   stay out of the repository (Bob, 2026-12-23); the reports formerly under `docs/reports/` have been removed.
