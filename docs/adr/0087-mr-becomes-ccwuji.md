# 0087: mr becomes ccwuji, and what Wuji's evidence rule asks of the landing

- **Date:** 2026-12-07
- **Who decided:**
  - Bob, PLAN-finish-wuji-2026-11-27 step 5 (Bob-chat-session #19662): codeteam-jj prepares and holds one order
    switching every mr call and path to `ccwuji`, with the exit codes renumbered, and lands it when Orc-Mortar calls
    the release.
  - Bob, through creator #25767 (REQUIRED): the switch is one squash, approved and held, built against Wuji develop
    ba3a9cfc, with Orc-Mortar's list (10:54): the exit codes, the tokens-saved file, the evidence rule, the Wuji-*
    trailers and refs/wuji* refs, the guard hook `exec ccwuji guard-hook`.
  - Bob, through creator #7777 (Wuji ADR 0031): the evidence rule `require = ["ccjin-proven", "approval"]`, which
    Wuji writes as `{"land": ["approval"], "publish": ["ccjin-proven"]}`.
  - The designer chose where codeteam records each piece of evidence, and named the cases that wait for Bob.
- **What changed in the spec:**
  - SPEC v5.5 §8 step 4, "The push": `mr publish` is now `ccwuji publish`, and `mr publish --no-push` is now
    `ccwuji publish --no-push`.
  - SPEC v5.5 §11: `[land] history = "ccwuji"` replaces `"mr"`. A team on ccwuji runs no jj once its milestone 7
    orders have published, and milestone 7 ends with no `.jj` folder, jj wrapper or `JJ` path left (fact 76855db7,
    which replaced the retired 2372fc3b).
  - SPEC v5.5 §11, new paragraph, "A team whose history is `ccwuji`":
    - Wuji's exit codes;
    - the evidence rule `ccwuji init` writes;
    - the evidence the landing script records: `approval` at G6 and `ccjin-proven` before the publish;
    - the publishes that wait for Bob.
  - SPEC v5.5 §21 step 2: `ccwuji would-merge` replaces `mr would-merge`.
  - SPEC-tatertot-stage5: every `mr <verb>` is now `ccwuji <verb>`, and "under Mortar" is now "under Wuji".
    - `commit-files` loses its "working name" note, since Wuji SPEC-cli 06 gives the name.
    - Seat names (Designer-Mortar), the map's file name and "Mortar 0.3.0" stay as they were.
  - SPEC-deck-savings, "Source": the deck reads `$XDG_STATE_HOME/ccwuji/savings.jsonl`, falling back to
    `~/.local/state/ccwuji/` as Wuji does, and labels it `ccwuji`. It does not read `~/.local/state/mortar/`.
  - SPEC-gortex-additions: the savings writers are ts, cctao and ccwuji.
- **Why:**
  - **One name.** Bob: "the tools change as they land". The plan's done condition is that jj and `mr` exist nowhere.
    So the specs name `ccwuji` alone and keep no second name.
  - **The exits.** Wuji's exits are now 0 done, 1 conflict, 2 usage or configuration, 3 refused, 4 busy, 5 git or
    the disk failed. The landing script reads them, so the spec says which code means what.
  - **Evidence at G6.** Wuji checks `approval` on each squash commit before `ccwuji land` touches integration. G6 is
    where codeteam checks the approval at the exact commit it lands (§8 step 1), and this includes an approval the
    squash kept through a move and that G6 re-records there. So G6 writes the record just before `ccwuji land`.
  - **Evidence before the publish.** Wuji checks `ccjin-proven` on the exact commit it pushes. On a ccjin team, that
    commit is G7's receipts commit, which adds only receipts to the tree G7 tested. So G7's pass is what the record
    states.
  - **An empty detail.** A record is written once. With the same detail, a second record for the same commit, such
    as a repeat of G6, is "already done" and never refused.
  - **What waits for Bob.** These codeteam rules, all Bob's, publish a tree G7 did not run on:
    - a comment-only batch skips G7 (§8 step 5, Bob 2026-11-13);
    - a batch landed again less a member goes through G8 without a second G7 (§8 step 4, S-104);
    - a hotfix runs none of G1 to G7 (§22).

    Under Wuji's rule, none of them has `ccjin-proven`, so Wuji refuses its publish. A team without ccjin has no
    `ccjin-proven` either.

    Recording it anyway would be a false record. Requiring nothing (`--require-none`) would set aside Bob's rule.
    Both would be the designer weakening a promise, which creator #25410 (4) reserves to Bob. So this is one question
    for Bob (product.md, "Bob's specs are fixed").

    The step 5 switch moves no team's history: no manifest sets `history = "mr"` today, so codeteam's setup has run
    `mr init` for no team. So nothing waits on the answer until the first team's history moves to `ccwuji` (milestone 7).
- **Not chosen:**
  - **Keeping `mr` as a second name**, or reading `~/.local/state/mortar/` beside the new file. Bob ruled out a second
    name, and Wuji does not read its old files either.
  - **Recording `approval` when Kong approves, rather than at G6.** An approval kept through a move is re-recorded
    only at G6 (§8 step 1). Recording at G6 covers every approved commit that lands, with one writer.
  - **Deciding the waiting cases here.** Two answers fit within the rules, and either one changes a rule of Bob's:
    run G7 on the exact tip in those cases (more runs), or give them evidence of their own (a change to his rule).
