# 0119: The publisher's move to main is a command that refuses open security findings

- **Date:** 2026-12-10
- **Amended 2026-12-23** by ADR 0189. §9 step 8's dirty checkout that stays with a NOTE now means a detached one. A
  worktree with the base branch checked out that holds a change the move cannot carry refuses the publish before the
  move.
- **Who decided:** Bob, on decision 5 of the Dan charter gap list (via creator #30157): "it needs a develop as do all
  teams; develop, main, candidate and request-worktrees". Creator relayed the rest: "the publisher step (candidate to
  main) refuses while a security finding is open, in code". The designer wrote the lines.
- **What changed in the spec:**
  - SPEC v5.5 §12 gains "The publisher's step is code". `main` moves only by `codeteam-land <manifest> release
    <commit>`, run by the publisher (the Backporter) once `candidate` holds what it releases.
    - **The refusal:** it refuses while any security finding is open on a change that reached the base after the last
      release, up to `<commit>`, and names each one.
    - **The move:** otherwise `main` fast-forwards to `candidate`, is pushed, and the release is recorded.
    - **The guard:** it refuses any other move of `main`.
    - **Where it applies:** codeteam-jj once it is on `develop`; another team once creator switches it.
  - §22 step 7: on such a team, a hotfix's release to `main` is `release <commit> --hotfix`.
- **Why:** The charter's always-true 6 says only the publisher's move to `main` stops for a security finding. Until
  now that stop lived only in Backporter role text (`roles/assistants/backporter.md`). codeteam-jj, on base `main`, had
  no publisher step at all: G8 moved `main` (`teams/codeteam-jj.toml:6`).
- **The designer's calls (for Bob to confirm):**
  - **Which findings refuse.** It counts the findings on what the release adds, following §12's earlier words: it
    "refuses a change that still carries an open security finding" (Bob, 2026-11-20, Q-develop-publish-gate (a)).
    So it does not count every open finding on the team. Read literally, "while a security finding is open" would
    hold `main` until the findings on code already released are closed too: today merge-production-1119b#1, #4 and
    #13, and agent-af2d0d88357440e95#1.
  - **The live checkout follows the base** (§9 step 8, unchanged). So on codeteam-jj each G8 is still the deploy to
    every team, and `main` becomes the stable line. product.md's "main ... is live for every team" then names
    `develop`; that is a rules-file edit, creator's at the switch.
  - **G9 is not a refusal.** Rule 12 makes the publish step a security gate only, and G9's failures are fixed
    forward. Which commit to release (one G9 passed on, as the charter orders) is the publisher's call, by its orders.
  - **The scope.** The command serves any team with a Backporter. It is in force on codeteam-jj from its switch, and
    on another team only once creator switches it. bench and aimodel (base `main`) and codegraph (base `ours`) are
    not on `develop`; whether "as do all teams" moves them is a question for Bob.

## Later the same day: main is what every team runs (Orc-Codeteam-jj #30163)

The designer changed three of the calls above. Orc's reading of Bob's answer was the right one.

- **The live checkout follows `main`, not `develop`.** §9 steps 8 and 9 (the checkout's move, the restarts and the
  rapid reload) now run at each `release`, not at G8.
  - **Why:** the gap the decision closed was that code reached every team with no publisher step and no security
    stop.
  - **What went wrong:** keeping the live checkout on the base would have left exactly that gap, with a `main` nobody
    runs.
  - **What the charter says:** `main` is "the branch other people use". On codeteam-jj, the other teams are those
    people.
  - So product.md's "main ... is live for every team" stays true. Only "main moves at G8" changes, to "at each
    release".
- **G9 is a refusal after all.** `release` takes only a `develop` commit whose G9 passed: the charter's order ("the
  full build and the tests between zones then run once, and the publisher moves that commit to `main`"), now that
  `main` is live. The one exception is a hotfix, `release --hotfix`, which takes the hotfix's own checks
  (`hotfix-tested`) instead.
- **`release` moves `candidate` too.** It moves `candidate` to the commit, then `main` to `candidate`, both
  fast-forward only. The security range is now `main..<commit>`, with no record of the last release. A tool repo
  whose Backporter prepares a scrubbed `candidate` gets its own lines when creator switches it.
- **One step was added:** after each G9 pass, the landing tool sends the publisher a REQUEST naming the commit.
  Without it, every team's tools would wait on the Backporter happening to look.

What still stands from the calls above:
- Findings are counted on what the release adds.
- The scope is codeteam-jj first.
- The question about bench, aimodel and codegraph is still open.
