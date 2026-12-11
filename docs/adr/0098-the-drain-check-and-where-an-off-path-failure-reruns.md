# 0098: The drain check, and where an off-path G7 failure's runs happen, on a ccwuji team

Date: 2026-12-08. Written by Designer-CodeteamJJ, on Coord-land #26564 and #26569 (milestone 7, part 2).

## What changed in the spec

- **§11, moving every team, step 2:** the landing script's check is `codeteam-land <manifest> drain-check [--json]`.
  - It is read only.
  - It prints one line for each item still open.
  - It exits 0 when nothing is open and 3 when something is.
  - A zone is at the base when its commit is the base's commit.
- **§11, "A G7 failure traced to no squash", where the runs happen.** They happen in the integration folder.
  - **The base run:** when ccjin's receipts for the base commit answer every failing check, nothing runs and nothing
    is backed out. Otherwise `ccwuji back-out` leaves the folder on the base, and each failed G7 step runs there.
    Failures are compared test by test.
  - **Case 1:** the batch lands again whole. Its tree is the one G7 tested, so G7's record stands; if the tree
    differs, G7 runs again.
  - **Case 2:** the one-out runs land the batch less one squash at a time, in landing order, and stop at the first
    squash whose removal clears the failure. G7 then runs in full on the rest, which is already landed.
  - **Case 3:** the members are held with `land-hold --because`, so the batch is not landed again.
- **§11 step 1:** "codeteam's milestone 7 set" now reads "orders", because part 2 is not a §17 set (Orc #26565).

## Why

- **The drain check's form** is Coord-land's, and the spec left it open. Exit 3 is the landing script's GATE exit.
  Equality with the base is the right test: every publish moves every v5.5 zone onto the base
  (`move_published_zones.py`). A zone anywhere else holds unpublished work, or a move still owed, which is an open
  item either way.
- **The integration folder** already holds the batch's build. `ccwuji back-out` is the only way Wuji puts it on the
  base, and landing again costs only merges (Wuji SPEC-land 03).
- **No back-out when the receipts answer.** This keeps Bob's "often nothing runs" cheap.
- **G7's record stands on an identical tree.** This follows the rule that test results go by content (§5 step 2).
- **My readings, not Bob's words:**
  - **Stopping at the first squash, in landing order.** Bob's answer (creator #26182) does not order the one-out
    runs.
  - **Holding the members in case 3.** Without the hold, a batch that may not publish would be taken again by the
    next landing and fail the same way. With it, the orchestrator decides when it lands again.

The freeze limit (creator #25410 (4)) holds. No check is dropped: a tree G7 did not test runs G7 again, and case 3
holds work back.

## Later on 12-08: a zone never cut

Coord-land #26628 asked about a zone with no branch: one never cut, such as orc on most teams. §11 step 2 now says
it is not open:
- It holds no work, so there is nothing of it to squash or publish.
- Counting it would stop every such team from ever draining.
- Under ccwuji, `ccwuji folder zone` starts a branchless zone at the base's tip (Wuji SPEC-cli 05).

## Later on 12-08: taking members off integration (Orc #26870)

- **The question.** Land's m7-set-landing found that `ccwuji back-out` returns integration to the base only. Land's
  jj code also resets it to points in between:
  - a set's earlier members, after a later member conflicts (§17 step 6);
  - each member in turn, in `reset_batch`;
  - the base's new position, after G8 is refused.
  Orc asked for a Wuji gap 12, `ccwuji back-out --to <commit>`.
- **Decided: not a gap.** §11 now has "Taking members off integration".
  - Wuji's spec answers it by design (SPEC-land 03, "there is no partial back-out"). For a set member conflicted after
    members before it landed, it says: "back out, then land again the batch's members that came before the set. No
    test has run yet at that point, so landing them again costs only their merges."
  - §8 steps 3 and 4 already put integration back on origin. `reset_batch`'s walk back, one member at a time, is how
    jj reaches the base. A refused G8 goes back to the base where it now stands, which is where a back-out leaves it.
  - A conflicted `ccwuji land` moves nothing (SPEC-land 03), so a member that is not in a set needs no back-out.
- **Why not the gap.** It would hold the cutover for a Wuji release, and buy only a few merges that cost no test.
- **Who decided.** Designer-CodeteamJJ, while Bob is away. Orc recommended the gap; the designer chose Wuji's
  documented path instead.
