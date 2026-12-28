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
