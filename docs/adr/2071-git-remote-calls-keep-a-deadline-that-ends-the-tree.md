# 2071: Git's remote calls keep a deadline, and a deadline ends the whole process tree

Date: 2026-12-28. Decided by: shared's proc-git-deadline, under SPEC-time-limits §2 item 1 (a call across the network
that is known to hang keeps its limit); the drain wording by Orc-Dan2x #16330, agreed by the designer. Recorded by the
designer.

## What changed

- `GitRemotes` calls (fetch, push, ls-remote and the like) take `timeout=`. A call that runs out raises `GitError` with
  `timeout` set, so a caller can tell a timeout from a refusal.
- `ProcAdapter.run` ends the whole process tree at its deadline, not only the direct child. A helper that git starts
  (ssh, a credential helper) cannot outlive the limit and hold the pipes open.
- After the kill, the output pipes are drained for at most 2 s, so the last output is read. SPEC-time-limits §3 item 2
  now lists this as part of the caller's deadline, not a limit of its own.

## Why

Remote git calls hang when the network does, and SPEC-time-limits keeps a limit on such calls. Killing only the direct
child left its helpers holding the pipes, so the call still did not return. The drain is bounded and serves the same
deadline, so it adds no new limit for Bob to keep.
