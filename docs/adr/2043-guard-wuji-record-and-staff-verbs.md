# 2043: the guard's Wuji record and staff seats' verbs

- **Status:** accepted.
- **Date:** 2026-12-25
- **Who decided:** the designer, on hooks' Wuji inventory as Orc #8991 brought it. Orc recommended yes to both.

## What changed in the spec

- **SPEC v5.5 §8, What an agent runs:** two sub-bullets.
  - "Every session, lane or staff": the refusal of raw moving `ccwuji` verbs covers every session and its
    subagents, so a staff seat runs `promote`, `back-out`, `squash`, `withdraw` and the rest only through
    `codeteam-land`.
  - "A Wuji folder record the guard cannot read": a `wuji-folder.json` that is present but unreadable fails closed.
    Writes there are refused, naming the file, and the snapshot reports the fault.

## Why

- §8 already said those verbs are the landing script's and refused to agents. The guard read "agents" as lanes and
  gated staff seats only on land, publish and publish-hotfix. The text now says what it meant, so the guard follows
  the spec. No new kind of check is added.
- A record that fails to read quietly turned off end-of-turn snapshots (the charter's always-true 5), shell-write
  records and docs protection, with no sign to anyone. §8 refuses what the guard cannot read, and a folder record is
  no different. A missing record still means "not a Wuji folder", so folders outside Wuji are unaffected.

## Options not taken

- **Gate each landing verb to the one seat whose job it is,** beyond the integrator's land and publish. The charter
  names only land and publish. `codeteam-land` already decides which step a seat may run, so a raw-verb gate per seat
  would be a second copy of that decision.
- **Fail open with a log line.** The log is read by no one at the moment the protection is off.
