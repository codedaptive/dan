# ADR 2082: Features are one parent with independent child requests

Date: 2026-12-29. Decided by Bob (creator #19918 and #19919, for Dan 1.x and 2.x); written by Designer-Dan2x for
Orc-Dan2x #19923.

## What changed

SPEC-branch-flow-v5.5 gains §17A. A feature is one parent work order with one child request per zone. A child names
its producers (`--needs`); it is cut on its zone plus only those producers' sides, joins, tests, lands and publishes
on its own, and its folder is removed right after its zone pass and verified push. A consumer lands after its
producers. A pass is invalidated only by a change to a producer side within the child's reach; unrelated changes,
docs included, invalidate nothing. Landing stays serial per zone. Only the parent's landing record waits for all
children. Set names, partner pins at the join, `tool-check --set`, `set --end` and the ready-set wait retire for
features cut under §17A; sets already named finish under §17.

## Why

§17's set made every member wait for every partner and re-checked members against partners they did not use, so one
slow or unrelated member held the whole feature. Dependencies run one way in practice; naming them lets each child
finish as soon as its own producers have.

## ccwkolib API (ccwkolib designer #910, draft ffd4eb2a §9c, relayed by creator #19939; not yet verified)

- `ccwko cut P`; `ccwko cut B --parent P --group <zone> [--depends-on A]...`, where A is an existing sibling.
- `ccwko feature P --store S --json` answers `{ok, parent, children: [{id, group, state, dependencies,
  unmet_dependencies, cleanup_pending}], parent_ready}`, children sorted by id. A direct producer is unmet until it is
  closed; `parent_ready` is true iff there is at least one child and every child is closed with none unmet. Exit 0
  even when false; an incomplete record is an error.
- `ccwko close B --clean-failed <error>` still closes; `ccwko cleanup-pending` lists `{id, group, error}` until
  `ccwko cleanup-resolved B --at T --actor X [--evidence E]` (idempotent).

Dan keeps execution, input relevance and cleanup retries, and closes a child's order at its zone pass plus verified
push (§17A step 3).

Gaps sent to ccwkolib through creator: no verb to add a dependency found after the cut; and whether `evaluate --order`
for a child compares only its own and its producers' revisions (§17A step 5).

## Amendment 1 (2026-12-29, Designer-Dan2x)

§17A gains, from Dan 1.x (Designer-Dan #19941, ADR 0293 amd 1): a withdrawn child, and a two-way dependency split along
an interface. From ccwkolib #917: exit 3 for a dependency on no sibling (nothing written), 4 for an absent parent, 5 for
a store fault, and an empty parent not ready. Dan records the producer revisions a child ran against, since
`ccwko feature` does not show them. From creator #19948: integration batching is unchanged; features add no waiting
on unrelated work. The order open/needs/show/ready proposal above is superseded by the draft §9c names.

## Amendment 2 (2026-12-29, Designer-Dan2x; creator #65689 via Designer-Dan #19964, mirroring Dan 1.x ADR 0293 amd 3)

§17A steps 3, 4 and 6: a child goes to its zone alone (tests, zone publication, squash, approval, cleanup), but the
feature lands on integration together: once `parent_ready`, the children's squashes land in one batch, producers
first, with no parent squash. Integration batching with unrelated work is unchanged.

## Amendment 3 (2026-12-29, Designer-Dan2x; ccwkolib #941 amendment 2b252aee, creator #19974)

§17A step 9 takes the confirmed contract: withdrawn children stay visible and never satisfy a consumer; parent_ready
needs one or more non-withdrawn children, all closed with none unmet; `ccwko add-dependency` adds a producer to an
open child with no recut; Dan passes the producer revisions as affected-input keys at result and at `evaluate --order
--revision [--revision-of]`. This closes the three gaps of amendment 1.

## Amendment 4 (2026-12-29, creator #20064)

The §9c API with #941 is on ccwkolib develop 5048ea8 (compile and integration passed; mirror df8682d adds docs only).
§17A item 9 cites it. It is for isolated checks; no live cutover.

## Amendment 5 (2026-12-29, creator #20097)

§17A item 9 records the verified 5048ea8 exits: duplicate child cut exits 3 `record-exists`; a new dependency on a
closed or withdrawn child exits 3 `transition-not-allowed`; a repeated edge exits 0 unchanged.

## Amendment 6 (2026-12-29, Kong #20163, Orc #20165)

§8 step 1 merged in approval order, which nothing ordered, so a consumer approved first could land before its
producer. Now a feature's children in a batch are ordered producers first by their recorded dependencies; approval
order governs only everything else.

## Amendment 7 (2026-12-29, land #20257, Orc #20261)

§17A item 9: a case-only duplicate child id answers exit 3 `id-clash`, not `record-exists` (5048ea8, creator #20096);
exit 3 carries a `rule`, exit 4 `error: not-found`.

## Amendment 8 (2026-12-29, Designer-Dan2x, Designer-Dan #20636, creator #66428)

§17A item 2 mirrors Dan 1.2 §17 step 5 (ADR 0293 am7): before a consumer's join or rebase, a producer tip its zone
no longer contains is replaced by the zone's current tip, only the consumer's patch is replayed, equivalence is
checked, rule-19 results are kept, and a real leftover conflict goes to the coordinator with no recut. Why: the
install-record layer's false conflicts in ccwko.py came from replaying a rewritten producer's old commits.
