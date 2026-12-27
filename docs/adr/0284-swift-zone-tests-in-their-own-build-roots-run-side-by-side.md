# 0284: Swift zone tests in their own build roots run side by side

- **Status:** built in rzsqkyzrrotonrzzwsmwmpqwknyouvmw.
- **Date:** 2026-12-27
- **Who decided:** creator, approving buildq's correction (#60779) in #60837 and asking the designer to settle the
  rule; the designer wrote it.

## What changed in the spec (zone/docs/build-queue.md, the team guarantee's port rule)

A Swift zone test's port was `swift` for the whole worktree, so every Swift check in a tree took turns. It is now
`swift <package root>` (the nearest folder holding a `Package.swift`, relative to the worktree) when the team's
manifest sets `[env] CODETEAM_SWIFT_BUILD_ROOT = "package"`, read from the job record (buildq #60842: the env
already reaches the job through `job_env_keep`, so no new manifest table is needed). Jobs in different package roots run side by side, and jobs in one root take
turns. With the key unset, or with no readable package root, the port stays `swift`, and a `swift` port matches
every `swift <package root>` port in its tree. Rust, the budget and the other holds do not change.

## Why

- **The evidence.** On Omega's Moot landing (08:06-08:43), about 80 land jobs queued. Every queued one was held by
  the per-tree port, never by the budget, and the 14 Swift checks ran one at a time for 23 minutes with the budget
  of 16 far from full (buildq #60779, from the queue files and `buildq-holds.log`).
- **Safe only where roots are separate.** Two Swift builds sharing one build folder or DerivedData can corrupt each
  other's build database. The queue cannot see where a test's own scripts build, so the team declares it; creator
  owns the manifest and knows the team's build layout. An undeclared or unreadable case keeps the old
  whole-tree turn (fail closed).

## Options not taken

- **Infer independence from the package folder alone.** SwiftPM's default `.build` is per package, but a team's
  scripts or `xcodebuild` may point packages at a shared DerivedData. A guess that is wrong corrupts builds.
- **Lift the Swift hold entirely.** That loses same-root exclusion, which is still needed.
- **Change Rust too.** Its packages share one cargo target folder, so one port per tree stays right.

## Proof

Buildq's focused tests: same-root exclusion, independent roots side by side, and the fallback to `swift` (key unset,
no `Package.swift`, unreadable root). Then the next ordinary Moot run is observed. No full proof is rerun.
