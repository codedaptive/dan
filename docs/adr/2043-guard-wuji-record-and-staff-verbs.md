# 2043: the guard's Wuji record and staff seats' verbs

- **Status:** accepted.
- **Date:** 2026-12-25
- **Who decided:** the designer, on hooks' Wuji inventory as Orc #8991 brought it. Orc recommended yes to both.

## What changed in the spec

- **SPEC v5.5 §11, What an agent runs:** two sub-bullets.
  - "Every session, lane or staff": the refusal of raw moving `ccwuji` verbs covers every session and its
    subagents, so a staff seat runs `promote`, `back-out`, `squash`, `withdraw` and the rest only through
    `codeteam-land`.
  - "A Wuji folder record the guard cannot read": a `wuji-folder.json` that is present but unreadable fails closed.
    Writes there are refused, naming the file, and the snapshot reports the fault.

## Why

- §11 already said those verbs are the landing script's and refused to agents. The guard read "agents" as lanes and
  gated staff seats only on land, publish and publish-hotfix. The text now says what it meant, so the guard follows
  the spec. No new kind of check is added.
- A record that fails to read quietly turned off end-of-turn snapshots (the charter's always-true 5), shell-write
  records and docs protection, with no sign to anyone. §11 refuses what the guard cannot read, and a folder record is
  no different. A missing record still means "not a Wuji folder", so folders outside Wuji are unaffected.

## Options not taken

- **Gate each landing verb to the one seat whose job it is,** beyond the integrator's land and publish. The charter
  names only land and publish. `codeteam-land` already decides which step a seat may run, so a raw-verb gate per seat
  would be a second copy of that decision.
- **Fail open with a log line.** The log is read by no one at the moment the protection is off.

## Amendment 1 (2026-12-25): every reader of the folder record

- **Who decided:** the designer, on shared's ff-wuji-record-corrupt (Kong's severity 2), as Coord-shared #9475 asked,
  with one amendment as Coord-shared picked.
- **What changed in the spec:** SPEC v5.5 §11's "A Wuji folder record the guard cannot read" gains "Every reader, not
  only the guard". Dan's own reads of `wuji-folder.json` fail closed too, shared's `wujiflow` coverage read included: a
  record that is there but malformed (not JSON, an unknown kind, a zone that is not a string, a path list that is not a
  list of strings) raises a fault naming the file and is never read as no record.
- **Why:** read as no record, a broken record makes a Wuji folder look like a plain one, and widening then works from
  no paths at all. That is the same quiet fault the guard's rule closed, met by a different reader. One rule for every
  reader keeps the two from drifting.

## Amendment 2 (2026-12-25): the .git pointer follows the record's rule

- **Who decided:** the designer, on zonetool #10721 as Orc #10733 brought it.
- **What changed in the spec:** SPEC v5.5 §11 gains "The `.git` pointer" under "Every reader". No `.git`, a `.git`
  folder, a `.git` file whose first line does not start `gitdir: `, or a git dir with no record means the folder is not
  a Wuji folder. A `.git` file that is there but cannot be read or decoded is a fault naming the file.
- **Why:** §11 named only the record, and two readers split on the pointer: zonetool's `wuji_request_dir` read any
  failure on `.git` as no record, while hooks' `wuji_kind` raised a fault for a pointer that is there but unreadable.
  Reading it as no record treats a Wuji folder as a plain one, the fail-open the record rule already forbids; the
  pointer is the first half of the same read. Hooks' reading matches. Shared builds the read once, in
  `dan.paths.folder_record`.
- **Option not taken:** read an unreadable pointer as not a Wuji folder. It lets a guard or a tool skip the folder's
  walls on a read error.
