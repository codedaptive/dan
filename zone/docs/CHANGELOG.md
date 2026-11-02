# Changelog

One line per accepted change: date and one sentence.

2026-11-02 The zone guard's ownership rule (zone folder, `owns`, other lanes' areas, reference docs, lockfiles) moved to `share/claude-hooks/lane_walls.py` so `codeteam push-up` can use the same rule (ruling R-3; the cli lane wires it in); a walled lane is now also refused a path that matches another lane's folder only in case.

2026-11-02 The zone guard no longer counts a case variant of a tracked top entry (`PACKAGES/x` beside tracked `packages/`, `readme` beside `README`) as the lane's own untracked root file, so such edits are refused for walled and zoned lanes alike (K-31).
