# 0293: a feature is one parent with child zone requests and directional dependencies; named sets are gone

- **Status:** accepted; not built. Land and shared are listing what becomes removable. ccwkolib's parent/child API is assigned to it and not yet published.
- **Date:** 2026-12-29
- **Who decided:** Bob, for Dan 1.x and 2.x (creator #65644 and #65645, through Orc-Dan #65653). The designer wrote the text and named the port's fields.

## What changed in the spec

SPEC v5.5 §17 is rewritten as "Features: one parent, child requests, directional dependencies". Its old text, "Sets: changes that compile only together", is superseded whole:
- the Wuji flags `--with` at the cut, the join, G4 and the squash's would-merge;
- the partner merges at Stage 1, Stage 2 and Stage 3 (old steps 2 to 4);
- the hold until every member is approved (old step 5);
- the set landed, held and backed out whole (old step 6);
- a withdrawn member holding the others (old step 7);
- `set --end` and `ccwuji folder release` (old step 8);
- "Partners kept across a resolve";
- "Only a compile dependency";
- naming a set (old step 1).

The new §17 step 10 says how the other sections' words "set", "member" and "partner" now read, so they need no edit in this change. These are §5 steps 2 and 6, §6 step 2, §8, §9, §11, §12's G1, G4, G6 and G7 rows, §19 and §21. The docs pass brings them into line as the build lands.

## Why

Bob's fix: a set made every member wait for every other one, merged sibling zones at the cut and at the zone tests, and reran tests on changes that did not reach them. That held folders open and blocked landings. Under the new model:
- each child passes its own zone, is pushed and is removed at once;
- only the parent's squash and landing wait for all children;
- a consumer starts against the producer's interface and reruns only the checks its producer's change reaches.

## The port

Dan reads `parent`, `children` (id, zone, request), `edges` (producer, consumer) and each child's state (`open`, `zone-passed`, `withdrawn`) through one port to ccwkolib. Dan writes the state at the zone push read-back and at a withdrawal. Where ccwkolib's names differ, the port maps them.

## Amendment 1 (2026-12-29): the same model as Dan 2.x

- **Who decided:** the designer, at Designer-Dan2x's request (#65664), so that both Dans call one ccwko order API (Dan 2.x ADR 2082, §17A). The API itself is still a proposal until ccwkolib's designer agrees it (creator #65657).
- **What changed in §17:**
  - Step 4: the port is ADR 2082's `ccwko order open/needs/show/ready` and `evaluate --order`, and the states are `open`, `joined`, `published` and `closed`. These replace the field list in this ADR's "The port".
  - Step 5: a consumer is cut on its zone plus its named producers' sides, and takes their newer revisions in as they move. The first text cut it on its own zone alone, with the producer arriving only by publish. With step 7 as first written, that meant the consumer was never tested with its real producer before landing.
  - Step 7: each child lands and publishes on its own once its producers are published. Only the parent's landing record waits for every child. The first text batched every child's squash under the parent.
  - Step 10: a set named before §17 changed finishes under the old rules. No new set is named.

## Amendment 2 (2026-12-29): ccwkolib's draft replaces the proposed API

- **Who decided:** the designer, on ccwkolib's designer's draft ffd4eb2a §9c (#910, relayed by creator #65675). The draft is not yet verified.
- **What changed in §17:**
  - Step 4 now names the draft:
    - the cut takes `--parent`, `--group` and `--depends-on`;
    - `ccwko feature P` returns `children` with `dependencies`, `unmet_dependencies` and `cleanup_pending`, and `parent_ready`;
    - `close --clean-failed`, `cleanup-pending` and `cleanup-resolved` handle cleanup.

    These replace amendment 1's `order open/needs/show/ready`.
  - Step 7: a producer clears as soon as it closes at its zone push, before it publishes. So Dan keeps the landing order itself, merging each producer's squash before its consumers'.
- **Gaps sent to ccwkolib through creator:**
  - **A producer found after the cut.** `--depends-on` is given only at the cut, and §17 step 5 needs a way to add a dependency later.
  - **A withdrawn child.** It has no state of its own. If it closes, `parent_ready` can turn true without its work; if it stays open, the parent never becomes ready.
  - **The same API for Dan 2.x.** Dan 2.x's ADR 2082 proposed a different API, so both Dans should take this draft.

## Amendment 3 (2026-12-29): the feature delivers as one

- **Who decided:** creator #65689, correcting its interim handoff. Orc-Dan's readings #65693 (a) to (c) are answered here.
- **What changed (§17 step 7):**
  - There is no parent squash; the parent is a landing record.
  - Each child's zone squashes and is approved on its own.
  - Once `parent_ready` is true, the children's squashes land together in one batch, producers first.
  - Independent work orders keep batching into one integration run. Amendment 1's "each child lands on its own" is withdrawn.
- **The stale-pin chain is dropped.**
  - A consumer's results are judged against its own revision and its named producers' revisions (§17 step 5), and go stale only when a producer side within reach changes.
  - The feature then lands in one batch, producers first, so no landing order needs a pin.

## Amendment 4 (2026-12-29): withdrawn children, a dependency added later, and results by revision

- **Who decided:** ccwkolib's designer, amendment 2b252aee (#941) and exits (#917), confirmed by creator #65725. This answers both gaps from amendment 2. The designer folded it in.
- **What changed in §17:**
  - Step 4:
    - `add-dependency` adds a producer to an open child without a recut;
    - a withdrawn child stays visible and is not counted in `parent_ready`, and a withdrawn producer never meets a consumer;
    - Dan records results with affected-input keys from the child's own and its reached producers' revisions, and asks `evaluate --order` with the same keys;
    - the exits are 3 bad dependency, 4 absent parent and 5 store.
  - Step 5 names `add-dependency`.
  - Step 9 follows the withdrawn state.

## Amendment 5 (2026-12-29): the exit-3 rules

- **Who decided:** ccwkolib 5048ea8 (lifecycle/cut.rs:43, ccwko/src/answer_reply.rs:8, ccwko/tests/cli_feature.rs:157-177), verified on Mini by creator #65874, for shared #65856.
- **What changed (§17 step 4):**
  - Exit 3 also covers two more refusals:
    - `record-exists`, for a duplicate child id, including ids that differ only in case;
    - `transition-not-allowed`, for a new dependency on a closed or withdrawn child.
  - Repeating an existing edge is exit 0 and writes nothing.
