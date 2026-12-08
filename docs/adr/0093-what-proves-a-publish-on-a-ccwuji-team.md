# 0093: What proves a publish on a ccwuji team

Date: 2026-12-07. Decided by Bob (creator #26146, answering Q-ccwuji-evidence); written by Designer-CodeteamJJ.

## What changed in the spec

SPEC v5.5 §11, under "A team whose history is `ccwuji`":
- **The evidence rule.** Land still requires `approval`. Publish requires any one of three names: `ccjin-proven` on a
  team that runs ccjin, or `g7-passed` on one that does not; `comments-only`; and `hotfix-tested`.
- **The evidence it records** adds three: `g7-passed` from a team's own G7 when it runs no ccjin; `comments-only`
  when §8 step 5's check, run on the whole diff from the base to the commit being published, finds only comments and
  docs; and `hotfix-tested` once a hotfix's own checks pass.
- **What a publish runs** (new): a batch landed again less a member runs G7 again on its new tip, after a G7 failure
  (§8 step 3) or after G8's second read took a member out (§8 step 4). A hotfix's changed functions join the next
  batch's G7 union.
- **What waits for Bob** now holds one narrower question, Q-ccwuji-offpath (below).
- **Moving every team, step 1:** Bob's answer is no longer a precondition. Wuji's publish rule that takes any one of
  several names joins the list of what a ccwuji release must carry, ahead of the seven verbs.
- Pointers in §8 steps 3 and 4 and a new §22 step 9.

## Why

Wuji ADR 0031 makes evidence a per-repository rule, and refuses any publish without the evidence the rule names. Six
teams run no ccjin, and three kinds of publish had no G7 on their tree: a comment-only batch, a batch landed again
less a member, and a hotfix. Bob picked (b) from the question (ledger report evidence-question-2026-12-07): every
publish carries proof that it was tested, and no team waits on a ccjin rollout. He added a mechanical proof for
comment-only batches ("a check, not a skip"), the hotfix's own record, and a real G7 for a re-land, "since the code
changed". Points (2) and (3) need Wuji's publish rule to take any one of several names, which it cannot say today, so
Bob put that first in Wuji's queue.

Two readings are mine, not Bob's words:
- "The next normal publish runs the full G7 on top of them" is written as: the next batch's G7 takes in the functions
  each hotfix since the last G7 changed, so the hotfix's code gets the integration tests it skipped. G7 runs by cover
  (ADR 0041), and the hotfix is already on the base, so without that its functions would not be in the union.
- The re-land's G7 applies only on a team whose history is `ccwuji`. Bob answered a question about ccwuji teams, and
  every team moves at once, so jj teams keep §8 as it was until they move.

## What is still open

A G7 failure that §8 step 3 traces to no squash in the batch leaves the whole batch landing through G8 under rule 13,
with a fix order to the failing code's zone. That batch has no passing G7, so it has no record Wuji would publish on.
It is Q-ccwuji-offpath for Bob. Until he answers, the batch waits, approved, and lands with the next batch, whose G7
runs on it and the fix.

Later on 12-07: Bob answered it (creator #26182), and ADR 0094 replaces that default. Wuji's spec also has its own
hotfix rule (SPEC-land 11, ADR 0048 there), so `hotfix-tested` moved from the publish names to that rule (ADR 0094).

The freeze limit (creator #25410 (4)) holds: each change adds a check or a test run, and none lets work through with
less.
