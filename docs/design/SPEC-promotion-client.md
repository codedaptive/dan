# SPEC: Dan 2.x's promotion-policy client (ccwkolib)

Date: 2026-12-27. Status: designed; build orders follow from it. ADR 2059.

Bob approved the shared promotion policy (creator #14935/#14936, moot bf2263f5-ddd2-422b-9e7b-19e89ddd6434). The
roles are split as follows:
- **ccwkolib** evaluates the repository's promotion policy through `ccwko evaluate`. The interface is creator's
  early interface, `ccwkolib` §9b.
- **Dan** orchestrates and enforces: it decides what happens next.
- **Wuji** keeps sparse checkout, ancestry, conflicts, merges and verified pushes, and stops reading evidence.
- **Jin** supplies test facts when it is enabled. It is off on dan-2x.

There is no second evaluator. Dan builds no evaluator of its own and keeps no proof store beside ccwkolib.

This spec says how Dan 2.x calls ccwkolib, which results it records, how it switches one call site at a time, and
what the trial proves. The inventory it builds on is land's report at 045a36c79 (row ids S, L, G, J, P, M below).

## 1. The client

1. **One interface, in shared.** `dan.ports.promotion.PromotionPolicy` is a protocol with two methods:
   `evaluate(transition, parent, revision, scope, policy, results, *, revisions=None, order=None, store=None) ->
   Evaluation`, and `record_result(order, result, *, store=None)`, which records one `PolicyResult` in a ccwko order
   or raises `PolicyFault`. `revisions` maps a requirement name to the revision it compares (`--revision-of`, ADR 2059
   amendment 2); a name it omits uses `revision`. `order` and `store` are forwarded as `--order` and `--store`.
   - **Which order** is §3.1's. The land and publish shadow evaluations pass each covered order when one is found;
     with none they evaluate without an order. They still supply the JSONL results through `--results`, and today's
     checks remain the deciders. Land does not pass an explicit `store` at these sites.
   - `Evaluation` is a plain record with `eligible` (bool), `requirements`, `missing`, `failed`, `stale` (lists of
     policy item text) and `reasons` (each alternative's own status).
     `state` is the order's state when ccwko answers one (an `order` was given), else `None`.
   - Land and runtime use only this interface (house rule 2). Land reaches it as `LandingPorts.promotion`, a field
     the program binds after the ports are built (house rule 3), as runtime's `RuntimePorts.git` is bound.
   Shared also exposes `FeaturePolicy` for feature orders: `cut`, `feature`, `add_dependency`, `close`,
   `cleanup_pending` and `cleanup_resolved`, with an explicit store. `Ccwko` and `FakePolicy` implement this port;
   feature answers include children and readiness, and cleanup queries return pending cleanup records. This adapter
   availability does not itself switch land's feature records from the local route (§3.1 and SPEC v5.5 §17A).
2. **The real implementation** is `dan.adapters.ccwko.Ccwko`. It runs `ccwko evaluate --transition --parent
   --revision [--revision-of NAME=REV...] --scope --policy <file> --results <file> --json`, `--revision` the default
   revision and one repeated `--revision-of` per name in `revisions` (a name it omits takes `--revision`), adding `--order` and `--store` only when the caller
   gives them (so without them no store is opened), and parses the answer. `record_result` runs `ccwko result` for
   the order with `--revision` and the result's other fields, repeated `--evidence` arguments and optional `--supersedes`, adding `--store`
   when supplied; success returns `None`. Shared's adapter supports both methods as of
   `lwymnmyznknrsmmwytquvvrrwzklmwov`; land's switch remains §3.1's separate work.
   - Unknown orders and a missing store raise `PolicyFault` with outcome `exit 4` and `exit 5`; a refused result
     keeps ccwko's rule as its outcome.
   - The fake (`FakePolicy`) keeps accepted results per store and order and picks fixture answers by exact request and
     stored history; it never judges promotion itself. Both run the shared promotion contract suite (house rule 6).
   - Exit 0 with `"ok": true` is an `Evaluation`.
   - Anything else raises `PolicyFault`, naming the outcome (`bad-policy`, `transition-unknown`, `bad-results`, a
     missing binary, unreadable JSON, or `io-error` when the client cannot write or read its temporary policy and
     results files).
   - A `PolicyFault` is a tool fault and is never read as a pass or as eligible.
   - The binary is `~/.local/bin/ccwko` when that file exists, otherwise `ccwko` on PATH (creator #15045).
3. **Read `eligible` explicitly.** Success is not eligibility. Every caller branches on `Evaluation.eligible`, and
   an answer of `ok: true, eligible: false` stops the transition. The four success-only sites today (L8, S26/L5,
   S29, S27 in J8) are where this must hold. A change reviewer fails any caller that reads only success.
4. **The stand-in** is `dan.fakes.promotion.FakePolicy`, which answers from a table of fixtures.
5. **One contract suite**, `lib/dan/contracts/test_promotion.py`, runs against both `Ccwko` and `FakePolicy` on
   every file in ccwkolib's shared fixture set (`crates/ccwkolib/tests/fixtures/promotion/`, read in place by path
   in the manifest's env, `CCWKO_FIXTURES`). So the fake cannot drift from ccwkolib (house rule 6).
   - When the fixtures are absent the suite reports `skipped: no fixtures` and does not pass.
6. **The policy has one home:** `dan.promotion.policy`. It builds the policy JSON from the team's settings and
   replaces `PUBLISH_EVIDENCE` and the `--require-*` flags (O1, O2). Dan writes the JSON to a temporary file for
   each call. ccwkolib never stores it.

## 2. The policy Dan 2.x passes

These are the transitions and scopes for Dan 2.x. Transition names are caller text, separate from the work-order
lifecycle.

| Transition | When | Parent | Scope | Items |
|---|---|---|---|---|
| `land` | G6, before the merge onto integration | the integration branch name | the zone | `approval` |
| `publish` | G8, before the publish | the base branch name | `integration` | `ccjin-proven\|g7-passed\|comments-only\|g7-no-new-failure` |

`reporters`: `approval` is accepted from `kong` and from `codeteam-land`, the landing tool approving docs-seat
squashes (J8). Every other name accepts any actor.

`hotfix` is not in the policy. Its requirement (`hotfix-tested`) has no recorder (O2), and hotfixes stay on the
current path until one exists (§6).

## 3. The results Dan records

A result is 9b's `{id, name, outcome, revision, scope, at, actor, evidence, supersedes}` (creator's reconciled
draft, ccwkolib-e2615d7). `outcome` is `pass`, `fail` or `held`. Land appends each result to
`<team>/results/<scope>.jsonl` at the moment it happens. That file holds the results Wuji's evidence holds today,
and replaces it: it is the store `--results` reads, not a second one. Every result's `evidence` names Dan's own
record of the event (the approval record, the landed.log row, the G7 record).

| Event (today's code) | Result |
|---|---|
| Kong approves a squash at commit C | `approval pass C`, actor `kong`, superseding the zone's previous `pass` or `held` approval result, if any; it never supersedes a `fail` (a send-back or a J10 rework fail stays the answer to its own commit) |
| Kong approves with a fix not yet folded (approve `--with-fix`) | `approval held C`, actor `kong` |
| The fix is folded and its diff equals the recorded fix, or kept_approval or a zone move keeps the approval at C2 (`rereview` `same_patch`; J4, J9) | `approval pass C2`, actor `codeteam-land`, superseding the held or carried result |
| The landing tool approves a docs squash (J8) | `approval pass C`, actor `codeteam-land` |
| Kong sends a squash back at C | `approval fail C`, actor `kong`, superseding the approval it answers |
| A landing fails, an off-path send-back removes approval, or a squash is withdrawn at C | `approval fail C`, actor `codeteam-land`, superseding the approval it answers. A landing failure uses the `g7-passed` result at the landing's integration position as evidence, or `land/landed.log` if unavailable; withdrawal uses `land/withdrawn/<change_id>.json`. |
| A zone is approved again at another commit while an older commit is landed (J10, reworked) | `approval fail <old C>`, actor `codeteam-land`, superseding the old pass |
| G7 passes or fails at integration tip T | `g7-passed pass T` or `g7-passed fail T` |
| Comment-only publish (P12), no-new-failure (P13), Jin proof (P2) | `comments-only`, `g7-no-new-failure`, `ccjin-proven` `pass T` |

When a drop removes other approval records in the zone, it also records `approval fail` at each other removed commit, superseding that commit's own pass, with the same actor and evidence. The caller's row can therefore supersede the same pass as that pass's own commit row.

**The rules are ccwkolib's; the client supplies facts** (creator #14993, #15038). The client keeps no copy of a
promotion rule:
- supersession before time;
- `held` until superseded;
- on equal `at`, `fail` before `held` before `pass`;
- malformed alternatives refused.

What the client still does is find the facts:

1. **Which result a new one supersedes.** Dan's records already say this: the approval chain, the send-back round
   and its answer, the fix request. Two of Dan's `>=` time rules stay. Each one decides a fact, and the fact is
   recorded as a supersession:
   - `_approved_after` (`landing/landing/unapproved.py`, using `landing/approval/approvals_at.py`): an approval at or after a send-back round answers that
     round. The approval is then recorded superseding the send-back's `fail`.
   - `made_after_approval` (`landing/approval/verify.py:89`): a commit made at or after an approval may inherit it.
     When the patch check also holds, the carried `pass` is recorded superseding the earlier approval.

   Because the supersession is explicit, ccwkolib applies it before time, so its rule that `fail` wins an equal time
   never meets these cases. That rule covers only results that are not linked to each other.
2. **That a patch is equivalent,** through Wuji's `rereview` `same_patch`. Dan records the carried pass only on a
   verified `same_patch` or fix match. Wuji gives no new patch identity.
3. **The revision for each requirement,** passed with `--revision-of`: the squash commit for `approval`, and the
   integration tip for the publish items. ccwkolib compares it, and the client never decides staleness.

**Lifecycle stays Dan's.** A withdrawn squash is refused before evaluation (J10 withdrawn). So is an unapproved
member found under the approvals lock (P5), and so is a tip that moved after proof (P6). An evaluation never
overrides these refusals.

**Eligibility is exactly `eligible: true`.** Anything else stops the transition: `false`, a missing field, exit 0
with `held` or `stale`, or a `PolicyFault`.

### 3.1 Order identity (creator #19849)

- **The ccwko order id is the work order's id**, the name `wo-cut` gave it. Its subjects are that work order's
  revisions: the request's joined revision, the zone squash that carries it, and the published tip.
- **A squash or tip covering several work orders** (a zone squash carries every request joined since the last one;
  a publish carries every squash in the batch): land records the result once in each covered order, the orders read
  from the squash's `Wuji-Request` trailers, and evaluates each covered order. The transition is eligible only when
  every covered order is.
- **The switch.** Land adds `record_result` beside the JSONL append, one call site at a time as §4 switches
  `evaluate`; once a site's orders answer the same as its JSONL rows in the shadow run, that site evaluates with
  `order` and the JSONL rows for it stop, in the same order (no shim). The JSONL file retires when no site writes it.
  In the landed shadow, approval and publication evidence with a corresponding result row is also recorded for each
  covered order; land and publish evaluate each covered order and compare the aggregate answer with today's decision.
  Recording faults go to `policy-shadow.jsonl` and do not decide the transition. Wuji evidence writes and JSONL rows
  remain in place; this is not the switch.
- **Gaps, not built until settled:** a docs-seat squash (J8) carries no work order; a hotfix has no work order and no
  recorder (§6); a squash with no `Wuji-Request` trailer. Each keeps the JSONL route until the spec names its order.

## 4. Switching one call site at a time

There are three call-site groups. Each switches on its own, behind today's Make path. A group switches only when
its shadow run shows no differences.

| Group | Sites | Today's decider |
|---|---|---|
| A. Publish | P3, P4, L8 (publish names), S29's evidence check | Wuji `--require-publish` |
| B. Land | J1, J3, J10, L8 (`approval`), S26/L5's evidence check | Dan's verify.py and Wuji `--require-land` |
| C. Moves | S34, J9 | Dan's `same_patch` |

For each group, in this order:

1. **Shadow.** Dan records the results (§3) and calls `evaluate` beside today's decision. Today's decision still
   decides.
   - Each disagreement is appended as one `policy-shadow` row to `<team root>/results/policy-shadow.jsonl`, beside the §3 results (the landing record holds one waiting landing and takes no rows): transition, revision, both answers
     and the reasons.
   - **Every evaluated site also writes one run row** to the same file: `kind: run`, the site, transition, revision,
     scope, `at`, and whether the two answers agreed. So an empty file means shadow never ran, never that everything
     agreed. §4 step 2's proof of a real shadowed landing is the run rows of that landing and publish (Orc #16906,
     option (a)).
   - A `PolicyFault` in shadow is a row, never a stop. G6, G8 and moved-squash approval now evaluate in shadow;
     G8 compares a successful publish with true and an evidence-missing refusal with false. Other publish outcomes
     have no comparison, so only a fault is recorded, with `today` null. An unreadable results file is a
     `bad-results` fault; an I/O error from evaluation is an `io-error` fault. A row that cannot be written emits
     a NOTE and does not stop the step. Rows also include `scope` and `at`.
2. **Switch.** `evaluate` decides, and today's check is removed in the same order (rule 1: no shim, no flag).
   - The switch is made only after the shadow rows for the group show no differences on the trial (§5) and on at
     least one real landing and publish. That landing is §5 item 6's isolated landing exercise until the team's live
     landing tool is 2.x (ADR 2067); live deployment is a separate step.
3. **Retire Wuji's part.** ccwkolib evaluates the policy once and Dan enforces it; Wuji does version control only
   (creator #21003, under Bob's approved shared promotion policy). On the new client path, a group's duplicate Wuji
   land or publish requirement and its redundant evidence writes are removed together once the isolated checks show
   equal required decisions for that group. Required approvals stay. The live Make path, the repos and the installed
   Wuji are untouched until the coordinated client cutover.
   - **Wuji candidate** (creator #21148): Wuji e6cc8915f (its SPEC-cli 01) removes all four `--require` options. The
     new client passes no requirement flags to that candidate, and no intermediate Wuji feature is added.
   - **Hotfix:** hotfix protection lives in Dan through the shared policy. Until tested hotfix evidence is enforced
     there, hotfix publication is unavailable on the new path. 2.x has no hotfix publish step of its own: the one
     way in is the integrator's `ccwuji publish-hotfix`, which the zone guard (hooks) refuses with exit 2, naming
     shared's `hotfix-unavailable` fault from `dan.promotion` (Coord-shared #21163).
   - The old client and the installed Wuji stay together, unchanged.
   - Remove `evidence add` (L8), the `--require-*` init flags (S7, O1) and `EVIDENCE_MISSING` (O6).
   - Remove FakeWuji's `_require` and `add_evidence` (F1), and `test_publication`'s evidence step (F3).
   - Nothing installs the new Wuji while any Dan 2.x code still calls `evidence add`. `codeteam-land` is part of
     that check.

Only one Dan version switches at a time. Creator says which goes first. Dan 2.x does not switch a group while Dan
1.x is part-way through a switch.

## 5. The trial

The trial extends the isolated 29-step trial that land ran on 2026-12-26: fixture `ccwkolib-interop-trial-1`,
compared with zero differences.

1. **Inputs:** the 29 steps, plus every case file of ccwkolib's fixture set at revision `4bd18ad`
   (`tests/fixtures/promotion`). The set is named by its revision, not by a count; ccwkolib's library tests, which
   have no fixtures, are not part of it. The inputs are
   identical to Dan 1.x's: the same files, read in place. Each run uses a fresh empty store.
2. **Dan 2.x cases added to the shared set,** from land's inventory §8d. They go to ccwkolib's designer as fixture
   files, so both Dans run them:
   - an approval carried by `same_patch` is eligible at the new commit;
   - a reworked squash's old commit is ineligible after the revoking `fail`;
   - a docs-seat approval by `codeteam-land` is counted;
   - G7 `fail` then `pass` at the same tip is eligible;
   - G7 `fail` at the tip with an older `pass` is ineligible;
   - equal-time `fail` and `pass` is ineligible.
3. **The comparison** is `compare.py` over `reference.json`, `dan1x.json` and `dan2x.json`, covering decisions and
   reasons. It must show zero differences.
4. **Each case run proves** (9b's transition `integration` is the `land` named here):
   - a work order that passes its zone tests advances to its zone, while the same results are ineligible for
     `land`;
   - a changed revision is `stale`;
   - a failed required test stops `publish`;
   - an ordinary checkpoint push asks no policy;
   - a successful zone test and a verified zone push close the order and remove its folder at once, even while
     `land` is ineligible.
5. **Conditions:**
   - The trial runs in an isolated repository and an isolated team, with local Make only and Jin off.
   - It writes no live record, makes no live switch and publishes nothing outside.
   - After the switch, one real landing on dan-2x is checked end to end: the landing, readback of the remote base,
     and removal of the folders.
6. **The landing exercise** (creator #16936). In the isolated team and repository, the 2.x landing command runs from
   source on one real change. Make decides and ccwko evaluates beside it in shadow (§4 step 1). It records:
   - the comparison, from the run and disagreement rows;
   - a readback of the isolated remote's base;
   - the removal of the folders.

   It installs nothing and switches nothing live. Dan 1.x's land runs the same fixtures, from the same location and
   revision. The exercise is not live deployment, which follows ADR 2067's switch criteria.

## 6. Not in this spec

- **Hotfix.** `hotfix-tested` has no recorder. Hotfixes keep today's path until a recorder is specified, and the
  retirement in §4 step 3 waits for it.
- **`Wuji-Request` counting for `--without` (G5)** stays a trailer read.
- **Work-order state in ccwkolib's store** (L3 partners, G11, G12, G16): a later spec, once the results above are
  proven. The order identity is §3.1's.
- **`ZonePorts.wuji` (Z3)** has no production caller. It is dead code, and zonetool removes it (rule 1).
