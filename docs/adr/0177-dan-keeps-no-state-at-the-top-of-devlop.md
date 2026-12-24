# 0177: Dan keeps no state at the top of `~/devlop`, and a test catches a new entry

- **Status:** accepted. Moves under way: shared's state-off-devlop-root (`dan.paths.state_root`, `metrics_dir`), hooks'
  ddfactory-off-devlop-root, deck's deck-metrics-dir, loop's sandbox-off-devlop-root; creator moves the build queue
  folder and its plist. Runtime's devlop-root-check joined (zone/runtime 8d8e3499f). The shared temp-home assertion
  is ordered after this ADR.
- **Date:** 2026-12-23
- **Who decided:** Bob, for where Dan keeps its state and for having a check (creator #43049, 2026-12-22). The
  designer (Designer-Dan, answering Orc-Dan #43155), for what that check is. The question came from Kong's sev 1 on
  runtime's devlop-root-check (runtime #43154).

## What changed in the spec

zone/docs/SPEC.md has a new section, "Where Dan keeps its state: never at the top of `~/devlop`", in the interface
part. It says:
- **What may sit at the top of `~/devlop`:** the team's own folder, the repo checkouts its manifest names, the
  tool installs `codeteam-move` places, and `.repos`, the bare-repository store that team manifests name (runtime
  #43253; added before this ADR was published). Everything else goes under `state_root(home)` (`~/.local/state/codeteam`) or
  inside the team's folder, and so does a `CODETEAM_QUEUE_DIR` when one is set.
- **One home for the paths:** every path a Dan program writes under home comes from `dan.paths`.
- **The check that fails:** every test that runs a Dan program under a temporary home ends with one shared
  assertion. It fails on any entry at the top of `HOME/devlop` that the test did not set up itself.
- **`check-team`'s row:** it keeps its list of the old names, `.repos` taken out, as a FIX row for each one present. It is a migration
  check that reads only.
- **No allowlist of the owner's repos.**

## Why

- **Bob's words ask for a check on what Dan writes.** A directory entry does not say which program made it. So a scan
  of a live `~/devlop` can find only names it already knows, which is Kong's sev 1. A test that runs Dan's programs
  under an empty temporary home sees every entry they create, under any name, before the code ships.
- **Option (b), an allowlist of the owner's repos, was refused.** It would fail at every clone, differ on each
  machine, and still not say whether Dan wrote the entry. Option (a), the named list, is kept for what it can do: show
  which old entries on a live machine still have to move.
- **One assertion, kept once.** The move orders already end in a temp-home ZIT showing nothing is written in
  `HOME/devlop`. One shared assertion makes that hold for every such test, so no copies drift (house design rule 1).
  It adds no new run: it rides tests that already run.
- **Not a question for Bob.** He set what is wanted. The way it is checked is a design call, and nothing in the
  governing documents says otherwise.
