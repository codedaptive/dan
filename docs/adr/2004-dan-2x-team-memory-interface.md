# 2004: Dan 2.x keeps a team's memory behind one port

- **Status:** accepted.
- **Date:** 2026-12-17
- **Who decided:** Bob, 2026-12-17, through creator (dan-2x #174, #194), for the shape: agents act only through Dan's
  verbs, never on storage; one port with two adapters, moot facts and ledger files, picked in the manifest; a fake;
  one contract suite that both adapters pass; role text names only the verbs. 1.x ships a small interim, and 2.x
  builds this properly. Creator placed it as step 3 and added its done line (dan-2x #203), on the designer's proposal
  (#200). The designer made the calls listed under Why.

## What changed in the spec
- New: §10 "Team memory" of `docs/design/SPEC-dan-2x-herdr-core.md`.
- §6: team memory is step 3, after one seat end to end and before the scheduler moves to events. The steps after it
  move up by one (they are now 4 to 10), and the step numbers in §5, §6, §7 and §8 follow.
- §8: done line 8, every seat reaches decisions, its handoff, the milestone status and questions only through the
  verbs, and the contract suite passes on both adapters.

## Why
- **The shape.** Role text that names moot calls or file paths ties every seat to one store, and it is wrong for a
  team without moot. With verbs, the role text is the same on both stores.
- **Questions stay in the file under both adapters.** The status bar counts them on every refresh and must always
  show that number (Bob, 2026-11-09). A network call on every refresh, or a moot outage, would break that.
- **The moot adapter uses the interim's subjects.** Facts filed since the interim agent file (Bob, 2026-12-17) are
  read without being moved.
- **No backend switches on its own, and a store that fails makes the verb fail.** Two stores that each hold part of
  the decisions are the double record this port exists to end.
- **`decide` keeps 1.x's name, and its file form if 1.x ships first.** Then the switch from 1.x moves no records.
- **Step 3, before the scheduler moves to events.** Steps 4 and 5 rewrite idle clear and the launch script, which
  read and write the handoff. With the port in first, they change once, not twice.
- **Three interim records are left out** (`current milestone`, `decision needed`, `next review`), because Bob's verbs
  do not name them.
