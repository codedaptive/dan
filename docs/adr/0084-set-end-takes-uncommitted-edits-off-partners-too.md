# 0084: Ending a set takes a request's committed work and uncommitted edits off its partners, and says what cannot come off

- **Date:** 2026-12-03
- **Who decided:**
  - Nagatha's finding 1 on land's squash `lwrxwzxy` (severity 2, codeteam #24278).
  - Land built the fix in set-end-committed-ancestry, which rides land's squash `nkxpvwzu`, and wrote the line it
    needs.
  - The designer wrote the lines (Orc-Codeteam-jj #25149).
- **What changed in the spec:** SPEC-branch-flow-v5.5 §17 step 8, the bullet on a member's open request when the set
  ends or drops it.
  - Ending a set, or naming it again without a member's zone, takes the work of every request of the released zones
    off its partner commits, held requests included. The committed work goes onto the zone side of its merge, and an
    uncommitted edit on the partner merge goes with it.
  - **A request that cannot come off** gets its own bullet:
    - one already conflicted is not moved;
    - where its work or an edit would conflict on the zone side, the conflicting part goes back onto its partner
      parents with its tree.

    Either way it keeps the set's name, one line names it, and the set still ends.
- **Why:**
  - **The case.** A lead committed on its first partner merge, and then the set ended. The tool cleared the set's keys
    without taking that commit off the partner commits. The request's next plain join could then move the zone's
    bookmark onto partner commits, and the zone's squash would carry another zone's unpublished work. Step 2 forbids
    that: each of the lead's commits holds only its own change.
  - **The old line said what, not how far.** "Its commits come off the partner commits" did not name the commits made
    on the merge, nor the edits left uncommitted there.
  - **"Stays in the set" needed a meaning.** Putting the conflicting part back on its partner parents leaves the
    request as it was, so its lead loses nothing. The set's name on its record says where it stands.
- **Not chosen:**
  - **Leaving the conflict on the zone side for the lead.** The lead would find its folder conflicted by a set end it
    did not make.
  - **Refusing to end the set while one request cannot come off.** `set --end` is the orchestrator's way out of a set
    held open (step 8), and it must not be blocked by one folder.
