# 2059: Dan 2.x reads promotion policy from ccwkolib

Date: 2026-12-27. Decided by: Bob approved the shared promotion policy (creator #14935/#14936, moot bf2263f5); the
designer chose Dan 2.x's client shape.

## What changed

New spec `docs/design/SPEC-promotion-client.md`. It specifies:

- one `PromotionPolicy` interface in shared, over `ccwko evaluate` with no store;
- the `land` and `publish` policy, with the policy's one home in `dan.promotion.policy`;
- the results Dan records, in `<team>/results/<scope>.jsonl`, which replaces Wuji evidence;
- three call-site groups, each switched alone after a shadow run with no differences;
- the extended 29-step trial, run on fixtures identical to Dan 1.x's.

## Why the choices

- **No store.** Dan's land and publish subjects are squashes and integration tips, not ccwko work orders.
- **Commits as revisions, with Dan appending carried passes.** Dan 2.x keeps approvals through `same_patch` and fix
  matches. 9b's exact-text rule cannot express that. Appending a pass at the new commit keeps the rule in Dan and
  needs no patch identity from Wuji.
- **Equal time: fail wins, for results that are not linked.** This is one shared rule for both Dans. Dan's own `>=`
  rules stay as the deciders of which result answers which (amendment 2; spec §3).
- **Shadow before switch.** The switch must not change a decision unseen.

Hotfix waits for a recorder, and work-order state in ccwkolib's store is left for later.

## Amendment 1 (2026-12-27, creator #14993)

The client keeps no promotion rule. Approval-chain precedence, outstanding fixes and the revision each requirement
compares move into shared evaluation; the client supplies the facts as 9b fields, which ccwkolib's designer defines.
Dan's carried passes and revoking fails are interim, written in shadow only, and are replaced before any group
switches. Why: two Dans with their own copies of a rule would drift, which is what the shared evaluator exists to
stop.

## Amendment 2 (2026-12-27, creator #15038)

The spec follows creator's reconciled 9b (ccwkolib-e2615d7):
- results carry `id` and `supersedes`, and `held` is an outcome;
- each requirement has its own revision, passed with `--revision-of`;
- supersession is applied before time, and `fail` wins unresolved ties.

Dan's carried passes, rework revokes and fix holds are now superseding results, no longer interim or shadow-only. A
group may switch once its shadow run shows no differences. Dan 2.x's `>=` in `_approved_after` stays as the rule
that decides an answer; that answer is recorded as a supersession. Wuji gives no new patch identity.

## Amendment 3 (2026-12-28, land #15426 via Orc-Dan2x #15436)

SPEC-promotion-client's row for Kong's approval said only that it supersedes "the zone's previous approval result",
which, after a rework fail, could be read as superseding that fail. It now says a pass supersedes the zone's previous
`pass` or `held` result and never a `fail`, which matches the J10 row and amendment 2. Kong's fix-forward
snowwrnv#1 (accept.py:53) asks for the same ordering.

## Amendment 4 (2026-12-28, land's choice via Orc-Dan2x #15454)

§4 step 1 sent each shadow disagreement to "the landing record", which holds one waiting landing and has no rows.
The rows now go to `<team root>/results/policy-shadow.jsonl`, beside the §3 results, as land chose; the writer is not built yet.

## Amendment 5 (2026-12-28, uklykpwn#12 via Orc-Dan2x #15618)

The spec names how land reaches the interface: `LandingPorts.promotion`, bound late by the program, as shared's
squash uklykpwn added it.

## Amendment 6 (2026-12-28, Orc-Dan2x #16906, option (a))

Shadow writes one run row for each evaluated site, not only for each disagreement. Without them, an empty
`policy-shadow.jsonl` could not tell "every answer agreed" from "shadow never ran", and §4 step 2 needs proof of a real
shadowed landing. Recording that proof in the landing record (b) or in land's run log (c) would split one record
across two places.

## Amendment 7 (2026-12-28, creator #16936)

Until the team's live landing tool is 2.x, §4 step 2's real landing is an isolated landing exercise (§5 item 6). The 2.x
command runs from source on a real change, with Make deciding and ccwko observing, and the run records the comparison,
the remote readback and the cleanup. It is kept apart from live deployment, which follows ADR 2067.

## Amendment 8 (2026-12-29, Designer-Dan2x; Orc-Dan2x #19848, decision ccwko-order-key)

§1: `PromotionPolicy` gains `record_result(order, result, *, store=None)` and optional keyword-only `revisions`, `order`
and `store` on `evaluate`; `Evaluation` gains `state` (None without an order), as shared's request wuji-evidence-ccwko builds them (not yet joined or published when this was written; 7a4d8852b
changed only its contract tests). Land and
runtime pass no order or store and record nothing through ccwko until the work-order state spec (§6) sets the subject
key; the results route stays the §3 JSONL file. Why: §6 already defers store-backed order state, and a subject key
chosen now would bind that later spec.

## Amendment 9 (2026-12-29, Designer-Dan2x; creator #19849 via Orc-Dan2x #19857)

Replaces amendment 8's deferral of the subject key. §3.1: the ccwko order id is the work order id; its subjects are
the joined revision, the squash and the published tip. A squash or tip covering several work orders records in each
(from `Wuji-Request` trailers) and is eligible only when every covered order is. Land adds `record_result` beside
the JSONL append and switches site by site after the shadow run agrees; the JSONL file retires when no site writes it.
Open gaps: docs-seat squashes, hotfixes and squashes without a `Wuji-Request` trailer have no order and keep JSONL.

## Amendment 10 (2026-12-29, Designer-Dan2x; lwymnmyz#12, oootswtz#1, Orc-Dan2x #20442)

Closes amendment 8's "not yet joined": shared's wuji-evidence-ccwko lands in lwymnmyz with `record_result`, the
optional `order`/`store` on `evaluate` and `Evaluation.state`, as §1 item 1 promised. §1 item 2 now states the real
adapter's `--order`/`--store` forwarding, `ccwko result`, the exit 4/5 faults and the fake's rule. Recording through
ccwko stays switched site by site (§3.1, amendment 9).

## Amendment 11 (2026-12-29, Designer-Dan2x, creator #20879)

ccwkolib d770413 and the installed 5048ea8 (`flag_kind.rs`) agree: `ccwko evaluate` takes `--revision` and
repeated `--revision-of NAME=REV`, and `ccwko result` takes `--revision`. SPEC-promotion-client §1 item 2 names
them. (Corrected after Kong's finding on xkyzsptr: the first wording dropped `--revision` from evaluate.)

## Amendment 12 (2026-12-29, Designer-Dan2x, creator #21003, question wuji-gate-drop)

§4 step 3: ccwko's policy is the one land and publish gate on the new client path. Wuji's `--require-*` init flags
and evidence writes are removed per group once the isolated checks show equal decisions, not after a new Wuji
build. Approvals and hotfix behaviour are kept; the live Make path and installed Wuji are untouched until the
coordinated cutover. Why: one policy evaluation, no duplicate gate (Bob's approved shared promotion policy).

## Amendment 13 (2026-12-29, Designer-Dan2x, creator #21148)

§4 step 3: the new client runs against Wuji candidate e6cc8915f, which has no `--require` options, and passes none.
Hotfix protection moves to Dan's shared policy; hotfix publication is unavailable on the new path until tested
hotfix evidence is enforced there. The old client and installed Wuji stay paired and unchanged.

## Amendment 14 (2026-12-29, Designer-Dan2x, Coord-shared #21163)

§4 step 3 names where the new path refuses a hotfix publish: shared defines a `hotfix-unavailable` fault in
`dan.promotion`, and hooks' zone guard refuses `ccwuji publish-hotfix` with exit 2 citing it. Why: 2.x has no hotfix
publish step; the guard is the one place that sees the integrator's call.
