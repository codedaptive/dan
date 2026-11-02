# Changelog

One line per accepted change: date and one sentence.

2026-11-02 The zone guard's ownership rule (zone folder, `owns`, other lanes' areas, reference docs, lockfiles) moved to `share/claude-hooks/lane_walls.py` so `codeteam push-up` can use the same rule (ruling R-3; the cli lane wires it in); a walled lane is now also refused a path that matches another lane's folder only in case.

2026-11-02 The zone guard no longer counts a case variant of a tracked top entry (`PACKAGES/x` beside tracked `packages/`, `readme` beside `README`) as the lane's own untracked root file, so such edits are refused for walled and zoned lanes alike (K-31).

2026-11-02 The manifest's top-level `orchestrator_owns` list (settled S-8) now names paths the orchestrator owns for every lane: `lane_walls.load_walls` takes `manifest=`, `Walls` carries `orchestrator_owns`, `refused_by` returns the orchestrator for a match ahead of every other rule, and the guard passes its manifest; `docs/internal/reference` joins `OWNED_DOC_DIRS` (Q-8), and the guard's `holds_zone` treats `docs/internal` as it does `docs/_public`.
2026-11-02 `bin/zone-tool` re-runs itself under the first Python 3.11+ it finds when started on an older Python (the push gate and some shells put the system 3.9 first), the same way `bin/codeteam` does (ruling #931).
2026-11-02 The stop hook's moot-note check now counts only a command that runs `git push`, `codeteam`/`codeteam2 push-up` or `zone-tool ledger close`, not text that names them in quotes, heredocs, `-m` messages or say lines (REQUEST #939).
2026-11-02 The zone guard's subagent and refusal notices name `docs/internal/reference` beside `docs/reference` in the zone's own SPEC and INTERFACE exception (`DOC_EXCEPTION`), as `OWNED_DOC_DIRS` does since Q-8; test `zone/tests/zone-guard-doc-exception.sh` (REQUEST #947).
2026-11-02 The zone brief (zone-guard.py `start`) lists the zone's own SPEC and INTERFACE from `docs/internal/reference` too, after those in `docs/reference`; `docs/_public` copies are still not listed; test `zone/tests/zone-guard-brief-internal-ref.sh` (REQUEST #956).
2026-11-02 The zone guard refuses an unwalled whole-repo lane's writes to paths the manifest's `orchestrator_owns` names, through `Walls.orchestrator_owned` and the pretool hook, naming the orchestrator (REQUEST #1015; test `zone/tests/zone-guard-orc-owns-unwalled.sh`); git commands are not checked there, so a `git` change to such a path is refused only when push-up pushes it.
2026-11-02 The zone guard now also refuses `git add`, `git rm` and `git mv` on paths the manifest's `orchestrator_owns` names, for an unwalled whole-repo lane, naming the orchestrator (Orc #1028; test `zone/tests/zone-guard-orc-owns-unwalled.sh`); `git restore`, `git checkout`, `git commit` and `git push` are not checked for that lane.
