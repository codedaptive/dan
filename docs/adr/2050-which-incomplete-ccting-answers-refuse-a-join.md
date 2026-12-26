# 2050: which incomplete ccting answers refuse a join

- **Status:** accepted.
- **Date:** 2026-12-25
- **Who decided:** the designer, on land's join-rebase-inputs as Orc #10259 brought it (creator #10234), amending land's
  and Orc's pick. The interim on unresolved names is not decided: it waits for Bob on `join-unresolved-interim-2`.

## What changed in the spec

- **SPEC v5.5 §5 step 2, "A pick it cannot make is a hard error"** says how each reason `ccting affected` gives for
  `complete: false` counts, and which files count as tests:
  - *which files are tests:* the join passes `--filter` with each of the team's test-file globs, quoted, one
    `affected` call per glob, since ccting honours only the last `--filter`;
  - *a file of a kind Ting does not index* (`bin/` scripts, `.sh`, `.toml`, `.json`) counts only by direct overlap;
  - *cut short:* the join asks with no depth cap that cuts the reach short; an answer still cut short refuses, owner
    Ting;
  - *not indexed:* refuses only for a file of Z or R missing from the index, owner Ting;
  - *unresolved:* names from outside the repository never count; an unresolved call into the repository's own code
    refuses. ccting reports both as one count. The designer's interim (do not refuse on this reason, record the count)
    is pending Bob's ruling on `join-unresolved-interim-2`. It is not approved policy, and it is not switched on until
    he rules (creator #10544). Nothing calls the pick complete while that count is above zero (creator #10313).

- **The same bullet's owner for an unresolved call in this repository's code** is Ting, and creator carries it there,
  not "the lane that declares the repository's resolution rules in Ting's project config": no lane here holds Ting's
  settings (Orc #10311). That covers a `host.<name>` call and a port bound at program start.

- **New bullet "With Jin off"** (land #10376, Orc #10377): with `land.jin = 0` the covers clause does not apply. G1 is
  one check, the tool-check through Make, whose cover is R and the tests ccting names for R. The join reruns it when
  that set meets Z and the tests ccting names for Z.
- **New bullet "A zone that keeps moving"** (Kong, via land #10376): up to 4 tries, then exit 7 with the request
  rebased onto the last tip and the G1 result for that move carried.

## Why

- Read literally, the old text refused every join: every answer on this repository carries unresolved standard-library
  names (`sys`, `pathlib`, `typing`), so ccting marks it incomplete.
- A standard-library or installed-package name cannot lead to a test in this repository, so it is not a gap in the
  pick. An unresolved call into the repository's own code, such as `host.<name>`, can hide one, so Bob's rule (no pick
  means no run) still holds for it.
- Cut short is a choice of depth, not a limit of the index. On `lib/dan/landing/folders/join.py` at depth 5 the
  answer was cut short and missed `test_cmd_memory_check_port`, `test_deck_app`, `test_deck_web_live` and
  `test_deck_web_server`; at depth 50 the cut-short reason cleared and all four were found. Accepting a capped answer
  would run fewer tests than the change reaches.
- Without `--filter`, ccting counts every file under a tests folder as a test and stops its walk there. The shared
  helper `tests/unit/landing_cases.py` is imported by 31 tests, so it hid all of them: `affected` on `membership.py`
  missed `test_land_folders_ccwuji_join.py`, which runs the real `membership.zone_set`. With `--filter 'test_*.py'`
  the helper is walked through and the test is found (Orc-Ting #10342, checked on land's folder). The designer first
  read this miss as an unresolved import; Ting showed the import resolves.
- A file that is not indexed matters when it is one of the changed files, since ccting cannot answer for it at all.

- With Jin off nothing supplies covers: ccjin 2.0.17 has no `checks` verb, `ccjin tests-for` refuses on `jin = 0`,
  and nothing in `lib/dan` reads covers. Keeping the clause would make land invent a covers store. Under Make the
  request's G1 is one tool-check, so its cover is what ccting says R reaches, and global rule 19 ("A rebase retests
  only where it touches the request") becomes one question: do the two reaches meet?
- A file Ting does not index has no dependents in any answer, so only a change both sides made can show that they
  meet there. Refusing on such files would refuse every join that touches a Makefile or a manifest.
- Exit 6 was the join's failed removal, which §5 step 4 retired. A caller reading older text would take a reused 6
  for that, so the moving zone gets a new number.

## Options not taken

- **Keep covers with Jin off and name a source for them.** No tool gives them; land would have to build and keep a
  covers store that Jin 2.0 then removes.

- **Land's and Orc's pick: refuse only on cut short or not indexed, never on unresolved.** It drops the refusal for
  unresolved calls into the repository's own code, which §5 names, and cut short at depth 5 would still have refused
  this join.
- **Refuse on every unresolved answer until ccting splits the two kinds.** That stops every join on this repository.
  It is the other option put to Bob.

## Amendment 1 (2026-12-25): Kong's items on land's join-rebase-inputs

- **Who decided:** the designer, on Kong's findings as land #10738 and Orc #10743 brought them.
- **What changed in the spec (SPEC v5.5 §5 step 2):**
  - the covers clause is marked as the rule for a team that runs ccjin, so it does not read against "With Jin off";
  - the join's exit 7 is its own code; `zit` and the zone push keep their own 7, not landed (§30), and the join does
    not use the shared not-landed constant;
  - with Jin off, a data file the tests read but Ting does not index meets the other side only by direct overlap.
- **Why:**
  - Exit codes are per command, and each command's spec names its own; one constant for two meanings would let a
    reader of land's code take a join that gave up for a push that failed.
  - The zone's tests start on the joined commit (§6, G4) and test the data file with the zone's code, so a miss at the
    join is caught before the squash. A rerun at the join for every data file would prevent no unrecoverable error,
    which global rule 10 requires of a re-check.
- **Options not taken:** count every unindexed file on either side as overlap, which reruns G1 at nearly every
  rebased join, since manifests and fixtures change often; give the join's give-up a new number, which costs a code
  change and buys nothing once each command names its own code.

## Amendment 2 (2026-12-26): Bob approves the unresolved-reference exception

- **Who decided:** Bob, through creator #12178, on the designer's question `join-unresolved-interim-2`.
- **What changed in the spec (SPEC v5.5 §5 step 2):** the pending interim is replaced by Bob's exception. When ccting
  returns a selection, the unresolved reason alone no longer refuses the join. The join records the unresolved count
  and marks the selection incomplete while the count is above zero. It keeps the repo's test-file filter, runs the
  selected checks, and still requires the zone's tests. It never widens the run, and never reads an answer ccting
  could not give as a selection. Every other reason to refuse stands.
- **Expiry:** the exception ends when ccting tells references from outside the repository apart from unresolved calls
  into its own code.
- **Why:** ccting counts the two kinds as one number, so refusing on it refused nearly every rebased join, and every
  rebase reran the request's tests (land's finding kuxwulmv#4). A test hidden behind an unresolved call into our own
  code is still caught by the zone's tests after the join.
