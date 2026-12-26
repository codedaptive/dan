# 0266: The team's settings go beside a tracked settings.json, as settings.local.json

- **Status:** accepted. Runtime built the link-by-name step in claude-hooks-in-tracked-dir (zone/runtime 6aec0e069),
  and the settings.local.json link and fault line in lrypynrzkvzqtqxnswrxwxsrluxprrwv. Amendment 2's move to the shared exclude writer remains pending.
- **Date:** 2026-12-25
- **Who decided:** the designer, on Orc-Dan's decision needed tracked-claude-settings (#54233), taking Orc's pick
  (c), with settings.local.json as its one route.

## What changed in the spec

1. **SPEC v5.5 §3, a `.claude` folder the repository tracks.**
   - The team's links go in by name. Each free name is listed in the shared `info/exclude` and checked ignored.
   - A name the repository already holds is left in place, and no tracked file is replaced or edited.
   - When `settings.json` is tracked, the team's settings go in as `.claude/settings.local.json` by the same step.
   - When that name is taken too, the seat starts without the team's settings, and its setup writes one §28 fault
     line naming the seat and both files.
2. **SPEC v5.5 §9, the restart's settings compare.** It also compares `settings.local.json` where that file carries
   the team's settings.

## Why

- **A seat without the team's hooks has no zone guard.** The charter's "what it does" 4 says a floor agent's edit
  outside its zone fails with an error, and the hooks are what make it fail. Option (a), reporting the seat as having
  no hooks, would leave every seat in such a repository unguarded.
- **Merging into the tracked file breaks the folder.** Option (b) writes the team's hooks into a file git tracks. The
  folder then shows an uncommitted change, so the join refuses it (§5), and the team's settings could be committed
  into the product's repository.
- **settings.local.json is Claude Code's own place for local settings.** Claude Code reads it beside `settings.json`
  and runs the hooks of both. It fits the exclude-and-link step runtime already built, so the change is one more name
  in that step. It also stays a file under `.claude`, which is what the restart compare reads.
- **No third route yet.** A repository that tracks both settings files has not been seen. Under creator #50151, no
  new control is added before a case recurs. The fault line makes the case visible if it comes.

## Options not taken

- **(a) As built, report the seat as having no hooks.** That leaves the seat unguarded.
- **(b) Merge the team's hooks into the tracked settings.json.** That edits a tracked file, and the join refuses the
  folder.
- **`--settings` at launch.** It touches no file, but it would need the launch script to know which seats need it,
  and the restart compare would have to read a file outside `.claude`. It stays available if the both-taken case
  ever recurs.

## Amendment 1 (2026-12-25): who compares settings at a publish, and settings outside the repository

- **Who decided:** the designer, on runtime #54388 and #54465 and Orc-Dan #54369 and #54469.
- **What changed (SPEC v5.5 §9, the restart's settings compare).**
  - Runtime owns the one settings reader (house rule 1). It exports a snapshot of each seat's resolved settings
    content and `seats_with_changed_settings` (runtime 084eb0efe).
  - Land's `after_promote` takes the before and after snapshots and calls it through `dan.runtime` (house rule 2).
  - Loop's `restart-when-safe` writes the mark.
  - The team-home settings copy is outside the repository, so a publish never changes it. A change there is
    creator's setup, and creator marks that restart.
- **Why.**
  - *The compare was owed, not optional.* Runtime found §9's settings compare unbuilt, with `seat_files` as the only
    settings reader. The spec states what Dan does, so the missing part was a work order and not a "when built"
    hedge.
  - *Content, not the diff, decides.* A seat reads its settings through links, so the publish diff can name a source
    while the file the seat reads is elsewhere. Comparing the resolved content catches every change a publish makes to
    what a seat reads.
  - *Team setup is creator's* (product rules: "Team setup is creator's"). A settings file creator copies into the team
    home changes only when creator changes it, so creator owns that restart.
- **The names as built** (runtime a6f3e1547, Orc-Dan #54520). The snapshot is
  `dan.runtime.seat_settings_digests(session, t, team)`, returning `{seat: {settings path: sha256}}`. The compare is
  `dan.runtime.seats_with_changed_settings(before, after)`. Landing holds no runtime session today, so the program
  hands it one.

## Amendment 2 (2026-12-25): one writer of info/exclude

- **Who decided:** the designer, on Orc-Dan #54674, from Kong's sev 3 on shared's info-exclude-one-home (4a6ec2053).
- **What changed (SPEC v5.5 §3).** `dan.paths.write_excluded(files, git, root, lines, mark=None)` writes every line Dan
  adds to a repository's `info/exclude`, and `dan.paths.excluded_text` is its pure core. It appends only the missing
  lines, writes the common directory's file from a linked worktree, returns whether it wrote, and raises git and file
  errors. Runtime's `link_excluded` and zonetool's ledger exclude move onto it once shared publishes.
- **Why.** Two copies of the same append, one in runtime for the team links and one in zonetool for ledger lines,
  break house rule 1. One function in shared, the lowest kit both reach, owns the file's format and the linked-worktree
  case.

## Amendment 3 (2026-12-25): a .claude that is neither tracked nor the team's gets no links

- **Who decided:** the designer, on Orc-Dan #55517, from Kong's lrypynrz#7 (runtime provision.py:82).
- **What changed (SPEC v5.5 §3).** In a launch folder other than the repository root, a `.claude` that is not the
  team's (its `.gitignore` does not read `*`) and that git tracks nothing under gets no team links. Setup warns
  `<folder>: neither tracked by git nor codeteam's; team links not made`, and the seat starts without them.
- **Why.** This is what runtime built, and §3 only described the tracked case. Linking into such a folder would
  put the team's files beside someone else's untracked ones, with no exclude to rely on and no owner to say they may
  be there. A warning with no change is the safe reading, and a seat that needs the links shows the line.
