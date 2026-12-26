# 0273: land's vmnkkuot batch, second part: the finish's remote, a stopgap status retry, proof-tree grace, exit 8

- **Status:** accepted. Each item describes code land has built. The status retry is temporary.
- **Date:** 2026-12-25
- **Who decided:** the designer, on Orc-Dan #55599, #55607 and #55630 (land #55581, #55605 and #55621), adding to
  decision needed vmnkkuot-land-batch (01ddf260, answered by ADR 0272). Land's pick is taken in each case, and Orc
  agreed with each.

## What changed in the spec (zone/docs/SPEC.md)

1. **The finish of an already-published landing (#25).** It compares the heads remote's base with integration,
   read through the one `heads_remote` reader. With no remote named (`local_only`, or `heads_remote = "none"`), or
   a base `ls-remote` cannot read, that half of the check is skipped.
2. **A stopgap retry of `ccwuji status` (#106).** Only a refusal naming a vanished sibling folder is tried again:
   2 s apart, at most 6 tries. It is removed once Wuji fixes the missing-sibling defect (Coord-land #51005).
3. **An owner-less proof tree (#144).** It is removed only once its scratch folder is more than 24 hours old. A
   tree whose owner is dead is still removed at once.
4. **The clean before a removal, exit 8 and the failed-removal line (#152, #153, #162).**
   - Every removal of a request folder runs one `make clean` first, and a failed clean never stops the removal.
   - Removed with a failed clean: `<wo>: removed; make clean exited N`, exit 8.
   - A close whose removal fails prints `kept <wo>: <tree> is still there; folder-remove <wo> removes it` and
     exits 6, as SPEC v5.5 §5 step 4 says.
   - The hourly sweep is silent on exit 8.

## Why

- **#25.** SPEC v5.5 §25 step 3 makes `heads_remote` the one reader of which remote holds the heads, and land's zone
  push, `checkpoint_remote` and runtime's `mirror_target` already read it there. A finish that hard-coded `origin`
  was a second reader, wrong on any team whose heads remote is not `origin`. A team with no remote has no remote base
  to compare. The old text already skipped the comparison when `ls-remote` could not read the base, so the skip
  extends a rule that was there.
- **#106.** The retry answers a defect in another tool with a known fix on the way, and it is narrow: one refusal
  text, about a folder other than the request's own, bounded in tries. Without it a race with any lane's scratch
  cleanup refuses a good join, and Moot's AriaMcpKit and NeuronKit each passed on one retry. It is recorded here so
  it is removed when Wuji ships its fix, not kept by habit.
- **#144.** A proof writes `owner.json` just after it registers its tree. A sweep in that window, reading "no owner
  file" as "dead", would remove a running proof's tree. That is lost work, which global rule 1 forbids. A day's grace
  covers the window many times over and still clears a true orphan.
- **#152 and #162.** Bob's 12-24 order has a lane run `make clean` when its work finishes. The removal is the point,
  so a failed clean must not keep a finished folder on disk. The caller still needs to know the clean failed, which
  is what exit 8 says. The folder is gone, so the sweep has nothing to keep and nothing to say.
- **#153.** SPEC v5.5 §5 step 4 already gives exit 6 (closed, folder kept) and a line naming `folder-remove`. The
  zone line Kong read, exit 0 with `<tree> not removed`, came from land's older copy. The code's `is still there`
  wording becomes the reason inside §5 step 4's line.

## Amendment 1 (2026-12-25): no retry on a vanished folder

- **Who decided:** creator #55669, which resolves vmnkkuot#147 through Wuji ADR 0179 (Orc-Dan #55675). It replaces
  item 2 above, the stopgap retry of `ccwuji status`.
- **What changed (zone/docs/SPEC.md, the check base).** A status refused because a folder vanished is a refusal at
  once, with no retry. Until Wuji's folder-gone outcome is installed, land knows the case by the `no folder at`
  line it already checks. Once it is installed, land reads exit 3 with JSON `outcome` `folder-gone` and `folder`
  the path, and never the line.
- **Why.** Wuji now owns the case and answers it with a stable field, so the retry would only hide what Wuji
  reports. My item 2 took land's pick before creator ruled. Creator's ruling stands, and the retry in
  `wuji_status.py` comes out.
