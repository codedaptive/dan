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

## Amendment 1 (2026-12-24): a folder the guard cannot place, on staff seats

- **Who decided:** the designer, on hooks #51800 (ff-tilde-quoted-chain, joined 54123c6e1), under Bob's guardrails
  ruling (creator #50151). This differs from hooks' pick.
- **What changed in the spec:** zone/docs/SPEC.md, the same paragraph. Take an `env -C` or `sudo -D` folder ahead of a
  `$( )` command that is a quoted `~` or a `~+`, `~-` or `~N`. The guard cannot place it, because strip_prefix
  collapses the `env -C` chain. A lane is refused the line. Every other seat (Kong, the docs and docs-review
  seats, the integrator, the designer and the orchestrator) leaves the folder unplaced, a documented limit beside
  `cd $VAR`, and judges the rest of the line by its own checks: a config write in it is still refused on Kong and
  the orchestrator. The seat list was widened from three seats to every seat but a lane on hooks #52001, as built in
  ff-tilde-staff-pass (zone/hooks 5294ec538), because the refusal is a lane rule.
- **Why:**
  - **The guard SPEC gives those seats a short list.** The designer and guard sessions get the package-manager
    checks alone, and the orchestrator gets only package-folder writes (zone_guard SPEC.md:118-125), as Kong read it.
    A line that writes nothing and runs no package manager is outside that list.
  - **Only a line built on purpose names a literal `~` folder.** Bob's ruling makes that a documented limit, sev 3.
  - **The earlier reading was a bug.** It judged the line at HOME, which is not the folder the shell runs it in.
- **Option not taken:** keep the refusal on staff seats as a narrow rule, with one spec line (hooks' pick). It is a
  new control with no recorded case that recurs, and it refuses lines those seats are not judged for.

## Amendment 2 (2026-12-25): `git -C` is a folder word too

- **Who decided:** hooks, in its `Chose:` line on wlqrnwxs#29, folded by the designer on Orc-Dan #55022.
- **What changed (zone guard SPEC, "Shell words and runners").** `git -C` joins `cd`, `pushd`, `env -C` and `sudo -D`:
  a quoted tilde as its folder leaves the folder unknown, and a lane is refused an unknown folder.
- **Why.** `git -C '~'` moves git's folder as `cd '~'` moves the shell's. One rule for every word that sets a
  folder keeps the quoted-tilde reading in one place (house rule 1).
