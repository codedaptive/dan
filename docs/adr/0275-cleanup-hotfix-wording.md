# 0275: the cleanup hotfix as built: the carried ended folder, the own-branch keep, the remote sort, the push deadline

- **Status:** accepted, built in land's hotfix-cleanup-deployed (f0b33c404 and its rework b81b4abc4, review PASS).
  One gap remains for develop-1.x: the NOTE for a folder kept because a path differs.
- **Date:** 2026-12-25
- **Who decided:** the designer, on Orc-Dan #55706 and creator #55710 (land #55704), writing land's draft of
  SPEC v5.5 §5 step 5 as built.

## What changed in the spec (SPEC v5.5)

1. **§5 step 5, an ended folder whose commits are carried.**
   - Only a clean folder on its own branch is checked.
   - Each own commit must be patch-equal (`git cherry`), and every changed path must have the same content on the
     carrying ref. Own commits that include a merge go to the join.
   - A path that differs keeps the folder with `kept <wo>: <path> differs on <ref>`.
   - A carried folder is removed and retired with `removed_by` `carried`, and a `drop_reason` naming the ref and the
     tip kept under `refs/wuji/dropped/`.
   - The deployed line searches only the zone ref.
2. **§5 step 5, the own-branch keep.** It prints `kept <wo>: found <ref>|detached HEAD; need <own ref>`, with one
   NOTE per HEAD, recorded in `ended_kept`.
3. **§5 step 6, the push deadline.** The push, the replay push and the read-back each have 10 minutes. Past that,
   the fault is `zone-push-timeout`, owner creator, nothing closes, and the command exits 7. §28 step 3's defaults
   table gains the row.
4. **§5 step 6, sorting the `heads_remote` value.** A configured remote, then a URL, then an existing local path,
   then a missing remote, which is `zone-push-unreachable`, exit 7, owner creator.

## Why

- **Carried folders.** ADR 0257 amendment 5 (Bob, via creator #54966) says patch equality alone never proves the
  work survived. The path-content check and the clean-checkout gate are what make "carried" safe to remove on.
  Keeping the tip under `refs/wuji/dropped/` means nothing is lost even then.
- **The merge guard.** `git cherry` does not see merge commits, so a folder with one could look carried while
  holding a resolution the zone lacks.
- **The deadline.** §28 step 3 gives every wait and run a deadline. A push to a remote that never answers would
  otherwise hold the close for good. Ten minutes matches the save-push checkpoint row. A remote that does not answer
  is unreachable, which §5 step 6 already gives to creator.
- **The remote sort.** The old reader treated any value holding `/` as a path, so a mistyped remote name that
  happened to hold one read as "local path". That gave the wrong fault and the wrong owner. Checking that the path
  exists separates a real local path (not a checkpoint remote) from a remote that is missing (team setup).

## What differs from the full rule

- **The zone ref only.** On the deployed line the hotfix looks for carried commits on `zone/<zone>` alone. A folder
  carried only on a live request branch or under `refs/wuji/dropped/` goes to the join, as before the hotfix. That
  is no new risk, and develop-1.x searches all three refs.
- **The NOTE for a differing path.** The hotfix prints the keep line but sends no NOTE. §5 step 5 gives a kept folder
  one NOTE to its coordinator, so develop-1.x sends it once per HEAD, as the own-branch keep does. This is not a
  hotfix blocker.
