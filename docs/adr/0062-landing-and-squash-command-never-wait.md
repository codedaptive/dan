# 0062: A landing and a zone's squash command never wait for each other

- **Date:** 2026-12-02
- **Who decided:** Designer-CodeteamJJ, on Orc-Codeteam-jj #24165, from land #24164 (preflight RED on
  landing-ignores-zit-lock). Land and Orc both picked this route. The sentence it replaces was the designer's
  (ADR 0027), not Bob's: Bob's words in creator #22176 (1) are "A landing never gives way to a zone's test lock", and
  "An approved squash goes ahead".
- **What changed in the spec:** SPEC-branch-flow-v5.5 §8 step 1, the ZIT-lock bullet.
  - **Was:** "Only the zone's squash command changes a squash that is out, so the landing and that command stay
    apart. A landing waits for a squash command that is already running. A squash command that would rework or
    withdraw a squash that is in a landing … waits for that landing or exits 3 naming it."
  - **Is now:** the squash command does not hold a landing either, and neither waits for the other.
    - A squash command never changes a commit: a rework, a fold or a withdraw makes a new one. Kong's approval names
      one commit ID, so G6 lands only a commit he approved.
    - A send-back or a withdraw drops the approval, under §9's approvals lock. One made before G6's read keeps the
      squash out of the batch. One made after it is caught by G8's second read, and that member leaves the batch.
    - A withdraw still refuses once the squash is on integration (§7 step 6).
- **Why:**
  - **The wait could not be built as written.** One lock serves join, ZIT, squash, rework, withdraw and widen
    (`share/codeteam_jj_zit_lock.py:7`), so a landing that waits for a squash command waits for a join or a ZIT run
    too. That is the wait Bob's rule removes. On 12-02 a designer's doc join holding orc's lock refused Nagatha's
    landing of an approved orc squash (Orc-Codeteam-jj #24030).
  - **The guard it gave is already there.**
    - The approval is held at one commit ID, and commit IDs never change. So a squash command running beside G6
      cannot make it land anything Kong did not approve.
    - A change after G6's read is caught before the publish. G8 reads each member's review again under the landing
      lock (§8 step 4), and every drop of an approval takes the approvals lock (§9).
  - **The wait for a landing was never built.** The landing held the lock only across the G6 merge, so a rework or
    withdraw between G6 and G8 was already left to G8's second read.
- **Not chosen:**
  - **A lock for squash commands only.** It would change shared's squash, rework and withdraw for a guard the
    approval's commit ID and G8 already give.
  - **Keeping the second half,** a rework or withdraw that waits for a landing in progress. It needs shared's
    commands to read the landing record. A replaced version can sit on integration beside its replacement until G8
    takes it out. G8 already handles that case, and it does so for any member sent back after it landed.
