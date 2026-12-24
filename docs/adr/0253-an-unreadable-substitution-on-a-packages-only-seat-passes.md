# 0253: On a packages-only seat, a substitution the guard cannot read passes

- **Status:** accepted. hooks drops the apply-or-patch branch from ff-subst-span-judging before it joins.
- **Date:** 2026-12-24
- **Who decided:** the designer, on hooks #51080 (finding tptsnkur#123), under Bob's guardrails ruling (creator
  #50151). This differs from hooks' pick, which was to fold the branch into the spec.

## What changed in the spec

zone/docs/SPEC.md, the unreadable-input paragraph: in the package-managers-only check (the staff seats, Kong and the
docs seats among them), a command substitution the guard cannot read passes with the rest of the line, whatever it
names. It is a documented limit. The line is not refused because it mentions `apply` or `patch`.

## Why

- **Only a line built on purpose hides a command that way.** The case was a `case` span holding a stdin `git apply`
  in a line the guard cannot read. Bob's ruling makes such a line a documented limit, sev 3, that opens no new round
  of fixes. Kong's review and the publish gate stay the checks for it.
- **A new control waits for a recorded case that recurs.** The ruling says so, and none is recorded.
- **The branch tested a word, not the command.** It would refuse an ordinary unreadable line that only mentions
  `apply` or `patch`. Bob's ruling asks that such false refusals be fixed, not added.

## Options not taken

- **Fold the branch into the spec** (hooks' pick). It adds a word test against a case nobody has met in ordinary work.
