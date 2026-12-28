# 2069: spawn_detached hands over a held lock, on POSIX only for now

Date: 2026-12-28. Decided by: the designer (decision warm-lock hand-over, Orc #15664, option (a)); Windows behaviour
from shared's spawn-lock-handover after gammaAI's proof (Orc #15966), interim until Bob answers
`windows-lock-handover`. Recorded by the designer.

## What changed

zone/docs/SPEC.md promises `Proc.spawn_detached(lock=token)`. On POSIX the child takes over the caller's lock with no
gap. On Windows the call refuses with `ProcessError`, because a child there cannot keep a byte-range lock once the
parent's handle closes. `ProcAdapter(files=...)` is wiring and gets no promise (ADR 2064 amendment 1). The same change
promises `dan.model.patrol`'s `LEAD_IN` and `ROUTING`, which make up `TEXT`.

## Why

The warm worktree's lock must be held without a gap, or the build queue can take a worktree mid-warm. POSIX can hand
it over. Windows cannot, as gammaAI proved, and refusing is better than starting a child that holds nothing while the
caller believes it does. Whether to design a Windows lock a child can hold is with Bob. If he chooses it, this ADR
gets an amendment.

## Amendment 1 (2026-12-28, Bob: `windows-lock-handover` option A, creator #16009)

Bob chose A, for isolated qualification only: on Windows the hand-over is refused and a warm runs without it, and no
competing build runs in that worktree while it warms. A Windows lock a child can hold stays a later design item.
