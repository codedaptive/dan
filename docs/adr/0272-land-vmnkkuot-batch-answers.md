# 0272: land's vmnkkuot batch: settled readings for docs-land, sets, owns globs, tool-check and fixes

- **Status:** accepted. Land builds #37 (ff-vmn-docs-land-in-flight), #70 (ff-vmn-retired-partner), #77 and the
  paths.py half of #118. The rest describes code already built.
- **Date:** 2026-12-25
- **Who decided:** the designer, on Orc-Dan's decision needed vmnkkuot-land-batch (01ddf260, #55584), from Kong's
  findings on land's squash vmnkkuot. Land's pick is taken wherever it gave one. Orc agreed with each pick.

## What changed in the spec

1. **SPEC v5.5 §26, docs-land (#37).** A docs squash already on integration in a landing in flight is refused,
   exit 5, naming the landing. It is not withdrawn, and its approval stands.
2. **SPEC v5.5 §17 step 8 (#70).** A partner given up with `folder-remove --drop` no longer holds `set --end`. A
   live partner that has not joined still holds it.
3. **SPEC v5.5 §17 step 3 (#77).** A joined partner's side is the commit on its zone that holds its join, even when
   its request ref is gone and no tip is kept. It is never the zone's newest commit. When none can be read, the join
   refuses, exit 5.
4. **zone/docs/SPEC.md, `owns` matching (#118).** An entry holding `*`, `?` or `[` is a glob for every reader, and
   `[...]` is a character class. A literal bracket is written as a class of one (`app/[[]slug]`).
5. **zone/docs/SPEC.md, tool-check exits (#135).** cctao's exit 1 records its findings as warnings, and tool-check
   passes with exit 0.
6. **zone/docs/SPEC.md, the check base (#23).** For a zone request with no partners, tool-check's base is the zone
   guard's request base (`request_base`), not a second `git merge-base`.
7. **zone/docs/SPEC.md, the fixes entry (#98).** Each id is settled on its own. Closed ids leave the entry. An id
   that could not be closed stays, with one stderr line.
8. **zone/docs/SPEC.md, the squash keys (#127).** `zone_at_commit` and `zone_for_squash` search `squash_keys`, which
   adds the docs seat's `docs:<request>` keys after `v55_zones`.

## Why

- **#37.** SPEC v5.5 §7 step 6 and ADR 0232 already say a squash on integration is not withdrawn or reworked until
  it is published or backed out. A docs squash is no exception, and dropping its approval mid-landing would strip a
  landing member of the approval G8 checks.
- **#70.** §17 step 4 already says a dropped source comes back only as a new request. A hold that waits for it
  could never be released, so `set --end` would refuse for good. A live unjoined partner is different: its work is
  still coming, and the hold keeps a merge from being taken off work that needs it.
- **#77.** §17 step 3 names the side as the commit that holds the join. The zone's newest commit adds unnamed work
  that lands alone, so a member's G1 could pass against code its set never named. Refusing when the commit cannot be
  read follows §28 step 1.
- **#118.** Dan's own manifests use classes in live entries (`zone/docs/[!b]*`, `v2/[!ct]*`,
  `v2/codeteam2/[!d]*`), so a literal reading of `[` would break Dan's own walls. Land's paths.py read an entry
  literally when the tree held a path of that name and as a glob otherwise. That made one entry mean two things
  depending on the tree, and the guard read it as a glob either way. One reading, in every reader, is house rule 1.
- **#135.** SPEC v5.5 §5 step 1 and §28 step 2 (Bob, 2026-12-18, house rule 3) say a rule finding warns and never
  refuses. The zone/docs/SPEC.md line predated that and was never brought in line.
- **#23.** The guard and tool-check must agree on which lines are the request's own. One function answers both,
  and it also handles a recorded `base`, which a bare merge-base does not.
- **#98.** Holding every id back until all closes succeed retried ids that were already closed. Settling each id
  on its own keeps the retry to the ids that still need it.
- **#127.** A docs seat's squash stands under `docs:<request>`. A search of `v55_zones` alone never found it, so
  `fix-folder`, `land-change` and `send-back` refused a docs squash that was out.

## Not changed

- **#47.** zone/docs/SPEC.md already gives `ccwuji after-publish [<published>] --move ...` with the published zone
  optional, which is what the adapter does.
- **#83.** There is no after-publish folder disposal to write a clean clause for. Under SPEC v5.5 §5 steps 4 and 6
  a folder goes at its request's close at the zone push, and SPEC-build-output-clean §2.1 says a publish runs no
  clean. The clause comes out of land's order.
