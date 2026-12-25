# 0262: The join keeps the folder everywhere the spec names it, with folder-remove by hand until the close is built

- **Status:** accepted. Land's hotfix-join-keeps-folder (f75501ed1, on develop-1.x aad68753a) makes the 1.x join keep
  the folder, exit 0 or 4, and write no `removed_by`, and makes the idle sweep leave every folder with an open record.
  The removal at the close (SPEC v5.5 §5 step 6) is not yet built on 1.x.
- **Date:** 2026-12-25
- **Who decided:** the designer, on Orc-Dan #53616, from Bob's lifecycle via creator #52208 ("Unit pass ->
  immediately commit into zone -> zone tests pass -> push zone to GitHub and read back SHA -> immediately close and
  remove checkout and all local work-order data"). ADR 0257 amendment 1 already made the decision. This ADR brings
  the lines that still said otherwise into line with it.

## What changed in the spec

1. **SPEC v5.5 §5 step 4.**
   - The join prints `joined <wo>: <zone branch>` and exits 0, or 4 when the zone folder's sync failed. It writes no
     `removed_by`, and the record stays live, marked `joined`, until the close.
   - The idle sweep leaves alone every folder whose record is open.
   - Until land builds the close, the removal is a hand step, `folder-remove <wo>`. It is taken in step 6's order
     and never earlier: after the zone's passing `zit` on a tip holding the request's joined commit, and after the
     remote's read-back holds that tip.
2. **SPEC v5.5 §6 step 3 (a failed G4).**
   - The fix is a new request, cut under its own name from the zone's newest commit, and worked by a new lead (rule
     21).
   - The failed request's folder stays until the first passing run that holds its joined commit closes it.
   - A cut of the same work order is refused while that folder is there.
3. **SPEC v5.5 §7, the squash paragraph.** A join keeps the folder until the close; it no longer removes it.
4. **zone/docs/SPEC.md.**
   - The `join` paragraph: the folder stays, with exit 0 or 4 and no `removed_by`. The recut line now says what
     item 2 says.
   - The removal hold names the close, not the join.
   - "zit's removals" becomes "zit removes no request folder".
5. **ADR status lines.**
   - ADR 0257's status line no longer says the release point is open.
   - ADR 0158's join half is marked superseded.

## Why

- **Bob's order is fixed:** join, a passing `zit`, the push and its read-back, then the close and the removal. A
  folder removed at the join, or at `zit`'s pass before the read-back, breaks that order. Several lines still
  described the old join, and land's Kong check filed them as a sev 1 spec finding (zone/docs/SPEC.md:2618 and
  :1205).
- **The hand step only fills the gap.** On 1.x, `finish_joined_folder` now has no production caller, and the close is
  land's next build. Leaving the removal unsaid would keep folders through integration, which §5 step 6 calls a
  defect (creator #53107). Naming `folder-remove` in step 6's order keeps the order without inventing a new verb.
- **The recut follows the code and rule 21.** `cut_zone` refuses `work order <wo> exists` while the request's folder
  is there (lib/dan/landing/wo_trees/cut.py). Rule 21 gives a rework a new lead in its own folder. A new request cut
  from the zone tip holds the joined commits, and its passing run closes both.

## Options not taken

- **Resume the same lead in its kept folder after a failed G4.** That goes against rule 21: a lead ends when its
  change joins.
- **Let `zit`'s pass remove the joined folders, as before.** That removes a folder before the push's read-back, which
  is out of Bob's order.
- **Leave the removal unsaid until the close is built.** Folders would pile up through integration, which is the
  retention creator #53107 forbids.

## Amendment 1 (2026-12-25): no hand removal; the keep ships with the close; failures are priority one

- **Who decided:** Bob, reconfirmed through creator #53641: "Do not ship f75501ed1 as a standalone change leaving
  joined folders on disk. Both Dan versions must close and remove automatically on passing zone tests and verified
  zone push. No wait for integration or manual folder-remove. Preserve unique unlanded work and treat failed zone
  landing as priority one." Creator #53670 adds: "Failed push or mismatch is priority one."
- **What changed in the spec:**
  - **§5 step 4.** The hand `folder-remove` step this ADR named is withdrawn. The removal is automatic, at the
    close. The join's keep ships only together with step 6's close, never alone.
  - **§5 step 6.** A failing `zit`, a failed push and a mismatched read-back are each the team's first priority.
  - **zone/docs/SPEC.md.** The `join` and `zit` lines say the same.
- **Why.** The hand step was my bridge until land built the close. Bob ruled it out by name, and he forbids shipping
  the keep alone. Land now folds the keep into zone-push-lifecycle (Orc-Dan #53652), so no bridge is needed.
