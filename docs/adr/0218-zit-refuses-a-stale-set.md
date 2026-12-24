# 0218: zit refuses a set it cannot run whole, and keeps the lone run of unrelated work

- **Date:** 2026-12-23
- **Status:** accepted. Land's recut-keeps-set (1779176b7, saved, not joined) needs one change before it joins: its
  case (a) refuses on a stale name only (below). Land carries the zone/docs/SPEC.md "zit's exits" line in its docs
  pass, since that section exists so far only in zone/land's text.
- **Who decided:** the designer, on Coord-land #47594 (Kong sev 2: no spec line, no ADR), from creator's wave3-c
  case (#45908) and Orc-Dan #46827 and #46876.

## What changed in the spec

SPEC v5.5 §17 step 4 gains two bullets:
- **"A set it cannot run whole".** `zit` refuses before the lock, any merge or any test, exit 5, with one stderr
  line. It does so for:
  - a stale name, meaning the set names a request of this zone that is no longer open (retired, dropped or
    replaced) while the zone holds request commits the set does not name;
  - a partner with no zone branch;
  - a partner past the base whose branch names no request of the set.

  A partner at or behind the base counts as present. An unreadable repository refuses nothing.
- **"Unrelated work still runs alone".** A member zone whose joined work carries no named order runs the plain G4,
  while every order the set names there is still open.

## Why

- **The failure was a stale name, not a lone run.** At wave3-c the set named the original `WO-cli-wave3-callers`.
  Its replacement `-d` was cut under a new name, so the set no longer named it, and `zit` ran it alone. The run hit
  35 errors from the missing partners (job 20261223-163417-db663c). A new name is a new request (SPEC v5.5 §4 step
  1), so the set must be named again. The refusal says so, before any test spends the check slot.
- **Land's case (a) as built was too wide.** It refused whenever the zone's own commits named none of the set's
  requests. That is also the case ADR 0185 and ADR 0159 settled the other way: a member zone with only unrelated
  joined work runs the plain G4, and its squash lands alone. Refusing it would bring back a21-pair at Xiu, where a
  set held cli's unrelated approved squash. The difference is whether the set's named order in this zone is still
  open. If it is open, its work has not joined yet, and the rest of the zone goes on. If it is retired, dropped or
  replaced, the set's name is stale, and running the zone would test the wrong composition.
- **Exact names only.** A suffix match would guess membership. Orc-Dan's direction, and land's build, forbid it.
- **The other two cases are plain.** A partner with no zone branch cannot be merged. A partner past the base
  holding none of the set's requests is ADR 0213's case: its set work has not joined.

## Options not taken

- **A "replaces" link written at the cut**, so that a recut under a new name keeps its set. It is new wo-cut schema,
  and Coord-land showed (19:58, to creator) that a same-name recut already keeps its set (`set_member.py:12`). Naming the set
  again is one command, and the refusal names it.
- **Refuse every member zone whose work names none of the set's requests** (case (a) as built). See above.

## Rows owed (land)

- a stale name, where the named request is retired, dropped or replaced: refused, naming the set;
- a member zone with only unrelated work, while the named order is open: plain G4, which runs;
- a partner with no zone branch: refused;
- a partner past the base with no request of the set: refused;
- a partner at or behind the base: runs;
- a near-miss name differing only by suffix: not a member.
