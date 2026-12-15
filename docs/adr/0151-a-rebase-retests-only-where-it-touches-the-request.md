# 0151: a rebase retests only where it touches the request

- **Status:** accepted, not built. Land builds it as join-rebase-touch (Orc-Dan #33504), beside join-g1-split-groups,
  in land's join path with `git diff` and `ccting affected`. Creator applies it to the live checkout as a hotfix as
  soon as its folder tests pass (#33511), and land's squash then replaces the hotfix.
- **Date:** 2026-12-12
- **Who decided:** Bob, 2026-12-12, global rule 19: "A rebase retests only where it touches the request". Creator
  carried it as REQUIRED (#33495). The designer folds it into the spec here (Orc-Dan #33520).

## What changed in the spec
- **SPEC v5.5 §5 step 2, the bullet on G1 after the rebase:**
  - Z is the set of files the zone's new commits changed, and R is the set of files the request changed;
  - only the request's checks whose covers hold a file in both Z and R run again, or a file on one side that
    `ccting affected` says the other side's changes reach;
  - every other check stands on its receipt;
  - when no check is in that set, nothing runs again, and the request joins at once.
- This replaces the 2026-12-11 wording (creator #31538): "`ccjin run` runs again only a check whose covered inputs
  the rebase changed".
- **SPEC v5.5 §1 principle 8, "ccjin's verdict stands"** (land #33670, Kong severity 1; Orc-Dan #33671), gains its one
  exception:
  - after a rebase, ccjin reads a check as not `proven` when the zone's commits changed its covers;
  - at the join, that check stands on the request's own `proven` receipt unless the two changes touch in its covers;
  - every other gate still takes ccjin's verdict as it stands.
- **SPEC v5.5 §1 principle 7, "A test result":** the result also carries to the rebased request wherever the two sides
  do not touch.
- **SPEC v5.5 §5 step 2, "The count of rebases":** each join that answers moved adds one to the request record's
  `rebases` integer. The patrol reads it and flags 3 or more.

## Why
- The zone's new commits are already proven, and the request is already proven on its own base. A check that covers
  only one side's files proves nothing new when it runs again.
- Under the old wording, a rebase onto zone commits that changed a check's covered files ran that check again, even
  when the request touched none of them. While it ran, another join moved the zone, and the request rebased again.
- Ting's server lead rebased nine times in 18.5 hours this way. Our own land and runtime leads ran 14 and 9 hours.
- When the two sides do not touch, nothing runs, so the gap between a rebase and the join is only the rebase itself.

## Not taken
- **A queue of joins in arrival order** (creator #33486). It was written into §5 step 1 earlier the same day and
  removed before it reached main (creator #33501, Orc-Dan #33508). With rule 19, a rebase that does not touch the
  request joins at once, so a queue would only add machinery.

## Left to others
- **Narrower reruns later.** Once ccjin knows each check's reach, the per-check rerun narrows further. The rule does
  not wait for that.
- **The patrol tripwire.** For the rare overlapping case, the patrol flags any request rebased 3 or more times and any
  lead older than 4 hours. That is loop's patrol-rebase-age (Orc-Dan #33505). The count it reads is in §5 step 2. The
  4-hour line is in loop's `Chose:` line.
