# 0131: develop, candidate and main, moved by integrate, promote and publish; the hourly copy is the mirror

- **Date:** 2026-12-11
- **Superseded in part:** step 3's mirror is retired by ADR 2045 (2026-12-25). The rest stands.
- **Who decided:** Bob, 2026-12-11, through creator #31212, answering the four calls in ADR 0130 (#31203): "(a)
  replaced: the installer asks the user to name the team's develop, candidate and main branches; any the user leaves
  blank get those names, and the installer makes the branches. Integrate pushes to develop; a new promote command
  pushes develop to candidate; a new publish command pushes candidate to main. (b) yes. (c) yes, per team. (d) yes."
  The commands are ccdan promote and ccdan publish, with codeteam names until ccdan exists. And, through creator:
  "backup" is the wrong word for the hourly copy of live zone and request branches to `refs/backup/*`. It is specced
  under a name that says what it does, kept apart from the develop, candidate and main flow. Creator suggested
  "mirror" and `mirror_remote`.
- **What changed in the spec:**
  - SPEC v5.5 §25 is rewritten.
    - Step 1: the installer, as before. Anything belonging to a team is asked again per team at `init`, with the
      installer's answer as the default.
    - Step 2 is new: the three branch names. They go into the manifest as `base`, `[branches] candidate` and
      `[branches] main`. `init` makes any branch the repository lacks.
    - Step 3: the mirror replaces the backup target. It uses `mirror_remote` (blank gives `origin`, and `""` turns
      it off) and `mirror_min`, and still writes `refs/backup/<branch>`. `backup` and `backup_min` are read no more.
    - Step 4: harness by harness, unchanged.
  - §12, "The publisher's step is code":
    - `release <commit>` (never built) becomes two commands. `codeteam promote <manifest> <commit>` moves
      `candidate` to a `develop` commit that passed G9. `codeteam publish <manifest>` moves `main` to `candidate`.
    - Only `publish` refuses open security findings, counted on `main..candidate`.
    - The live checkout follows `main` at each `publish`.
    - A team without the three branches is refused both commands, naming the missing branch.
  - §9 step 8 and §22 step 7 name the new commands in place of `release`.
- **Why:** Bob replaced the backup-target setting with the branch flow every team now has. The flow existed in §12
  for codeteam-jj since 12-10 (ADR 0119), as one command. Two commands let a Backporter that scrubs work on
  `candidate` between them.
- **The designer's calls:**
  - **Who asks for the branch names.** A team's branches are per repository, so `init` asks them, with the
    installer's answer as the default. That follows Bob's (c), "per team". `init` makes the branches, because only it
    has the team's repository.
  - **Manifest keys.** `base` stays the develop branch's key, because every gate reads it. `candidate` and `main` go
    under `[branches]`.
  - **Promote holds no finding.** Rule 12 and §12 make the move onto `main` the only step that stops for a security
    finding.
  - **The mirror's remote and refs.** A blank answer gives `origin`, so no running team's copy changes. The refs stay
    `refs/backup/<branch>`, because the patrol, the branch audit and the sweep all read that path, and the refs
    already on remotes keep working.
  - **Running teams.** Creator renames `backup` and `backup_min` in every running manifest in the same batch as the
    code. Creator also adds `[branches]` when it switches a team to the flow.
- **Added 2026-12-12** (Orc-Dan #32599, runtime #32597). §25's preamble still quoted Bob's #31188 item (1), with
  `candidate` as the default backup target, and so it read as contradicting step 3's `origin`. A note after the
  quotations now says three things:
  - item (1) is the "(a)" Bob replaced;
  - the hourly copy is step 3's mirror, where a blank answer gives `origin`;
  - where the preamble and the steps differ, the steps hold.

  No decision changed.
