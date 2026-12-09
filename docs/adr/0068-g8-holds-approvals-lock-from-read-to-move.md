# 0068: G8 holds the approvals lock from its second read until origin has moved

- **Date:** 2026-12-03
- **Who decided:** Designer-CodeteamJJ (#24317), on Orc-Codeteam-jj #24316, from Kong's severity 2 finding on land's
  landing-ignores-zit-lock (land #24315). Kong, land and Orc picked it. Land proposed the wording (Orc #24401); the
  designer adopted it with two changes, below.
- **What changed in the spec:** SPEC-branch-flow-v5.5:
  - **§8 step 4.** G8 reads each member's review again under the landing lock and then the approvals lock. It holds
    the approvals lock from that read until origin has moved, around nothing else. The read that integration is
    proven runs before the lock is taken, and a refusal's resets run after it is released.
  - **§8 step 1.** A send-back or a withdraw takes no landing lock. It waits at most for G8's hold of the approvals
    lock, never for the rest of a landing. One made while G8 holds it finds the squash published. Nothing falls
    between the read and the move.
  - **§7 step 3.** A send-back of a squash already published is refused, exit 5: nothing is recorded and its approval
    stands.
  - **§9.** The approvals lock is held only for its writes, and by G8 from its second read until origin has moved.
    Its holders are named by what they write: every step that drops an approval, or writes a review record G8's
    second read reads. `sent-back-drop` joins them.
- **Why:**
  - **The gap.** ADR 0062 relies on G8's second read to catch a send-back or withdraw made after G6. One made after
    that read and before the move was caught by nothing, so a squash Kong had just sent back could publish.
  - **The rule that seemed to stop it was mine.** §9's "held only for that write" was the designer's wording in
    ADR 0038. Bob's rule there (creator #22757 (c)) keeps the landing lock off the zone moves. G8's read and move
    already run under the landing lock, so his rule is untouched.
  - **The hold is short.** Nothing else runs under it. The ccjin proven read, which can take time, runs before it.
    The read under it (`unapproved_members`) takes no approvals lock of its own, and the refused path
    (`reset_landing`) runs after the release, so G8 never waits on itself.
  - **A send-back after the move has nothing to send back.** Origin is never rolled back (Stage 7 step 4) and a
    published squash is never withdrawn (§7 step 6). A finding on published code is a fix-forward.
  - **The designer's two changes to land's wording.** §9 names the holders by what they write, so a later command
    that writes a review record G8 reads is covered without a new line. §7 step 3 gives the reason for refusing a
    send-back after the publish.
- **Not chosen:**
  - **(b) Stating that the window exists.** That leaves a sent-back squash able to publish.
  - **Holding the landing lock in send-back and withdraw.** That makes them wait for a whole landing, which
    ADR 0062 removed.

Later, on 12-08 (Coord-land #27611, from tao #27457, order rework-lands-approved): a squash reworked and approved
again after G6 landed it was published at its old commit. G8's second read took out only a member sent back or
withdrawn after it landed; a rework is neither, and its new approval named the new commit while the landed one still
went up. §8 step 4 now names a member reworked after it landed beside those two: one not approved again at the commit
that landed is not published, on either history. A rework is not refused once the squash is on integration, as a
withdraw is, since §7 step 1 lets a squash that is out be reworked; the second read is where it is caught. This adds a
check and drops none.

The same day (Coord-land #27629): "reworked after it landed, and not approved again at its commit since" was read
both ways, as covering a rework not yet approved again too. §8 step 4 now says which. A rework approved again at its
new commit takes the landed member out, since the approval that stands names another commit. A rework not yet
approved again leaves the approval at the landed commit standing, so that commit publishes: Kong approved it and G7
tested it, and the rework's work waits for his review of the zone's next squash, as §9 step 3's re-check already
sends it. Holding it back would add no proof, and catching it would need a history read inside G8's approvals-lock
hold, which §8 step 4 keeps to reads of the review records. §12's G8 row names the reworked member too.
