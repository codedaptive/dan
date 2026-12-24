# 0210: land's tool-check answers a call whose paths a kept pass already checked

- **Date:** 2026-12-23
- **Status:** accepted, not built (land's tool-check-through-slot reuse)
- **Who decided:** the designer. Coord-zonetool raised it (#46948), on Orc-Dan's order tool-check-wo-alone (#46919).
  Zonetool held that order, because ADR 0202 settles the argument list the other way.

## What changed in the spec

`zone/docs/SPEC.md`, land's `tool-check`, gains "A kept pass answers the same check".
- **What is kept.** On the `cctao` path, a clean run in a request folder with a clean HEAD keeps its pass: the tree,
  the base, the rule file digest, the `cctao` version and the paths it checked.
- **When it answers.** A later call answers from it only when HEAD is clean, those values all match, and every path
  given was checked by the kept pass. A call with no paths matches only a whole-tree pass.
- **What is never reused.** Teams with `check_command` are not reused, as before.

## Why

- **The two callers could not meet.** Orc-Dan's order asked zone-check to send `--wo` alone, so that land's reuse,
  which fired only when no paths came, would answer `make zone-test-one`. But ADR 0202 (creator #46148 and #46150, no
  silent passes) has a clean request folder send the request's own committed changed files plus `--wo`. That keeps
  every program in a compound command checking real files. So the fix belongs on land's side.
- **Same inputs, same answer.** Zone-check and `tool-check --wo` now check the same file list on the same tree.
  Running `cctao` again proves nothing new (charter, always true 7; global rule 10).
- **The reuse test is coverage of the given paths.** Zonetool proposed reusing when the given paths "cover the
  request's diff". A test that way round could answer a call naming more files than were checked. So the test is
  the other way: every given path was checked.

## Options not taken

- **`--wo` alone from zone-check.** This would bring back the silent pass ADR 0202 closed. A syntax check earlier in
  a compound command would get no files.
- **No reuse.** Every `make zone-test-one` in a request folder would rerun `cctao` on inputs it has already passed.

## Amendment 1 (2026-12-23): a no-paths pass is the own diff; the join takes only today's rules (Coord-land #47459)

- **The wording was wrong.** The spec called a no-paths kept pass a whole-tree check. In a request folder, a no-paths
  `tool-check --wo` checks the request's own committed changed files (ADR 0202). So zone-check's call, which names
  those same files, never matched it. That failed safe, since it reran `cctao`, but it was the rerun this ADR
  exists to remove. Now a no-paths run records the own-diff list it checked, and a call naming paths in that list
  matches. The same tree and base fix the same own diff, so a later no-paths call matches too. Outside a request
  folder, a no-paths run still checks and records the whole tree.
- **The join reads the same inputs.** Land's join now refuses a tool-check record made under another rule file or
  another `cctao` version. SPEC v5.5 §5 step 1 gains that bullet. It is global rule 10's test turned around: a pass
  under other rules judged other inputs, so it does not answer this check. A `check_command` team's record carries no
  digest or version and is taken as before.
- **Option not taken:** keep the whole-tree wording and leave the rerun. That spends a `cctao` run on inputs already
  passed, at every `make zone-test-one` in a request folder.

Rows owed (land): a no-paths pass answers zone-check's own-files call at the same tree; a named path outside the
own diff runs `cctao`; and the join refuses a record whose digest or version differs, naming `tool-check --wo`.
