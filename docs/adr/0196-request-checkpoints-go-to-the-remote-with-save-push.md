# 0196: request checkpoints go to the remote with `ccwuji save-push`

- **Status:** accepted, not built. Wuji's cli lane builds the verb (WO-cli-save-push, Orc-Wuji #20042). Dan's side is
  ordered by Orc-Dan from SPEC v5.5 §32: the adapter, the three checkpoints and the publish's delete, the guard's
  verb list, the leads' role text, the init remote, and the mirror's stop. Nothing rolls out until §32 step 8's proof
  passes.
- **Date:** 2026-12-23
- **Who decided:** Bob, through creator: #45018 (required and discretionary checkpoints, no timed mirror, no second
  Dan push, no Kong check), #45020 (the command must make the remote push obvious; `save-push`), and his approval at
  12:53 (the name settled, bare save stays local, "handle failure explicitly without advancing a required
  checkpoint", ordinary remote branches including on public repos, proof against an isolated remote before rollout,
  Make with Jin off). The designer picked the trigger points and wrote the lines.

## What changed in the spec

- **New §32.** It covers:
  - the verb's shape Dan calls, and what Dan reads from its answer;
  - the remote (`heads_remote`, given to `ccwuji init --remote`);
  - the three required checkpoints: tool-check, join, and removing a folder that holds work its zone lacks;
  - what a failure holds;
  - the agents' own checkpoints;
  - the remote branch's delete at the publish;
  - the mirror's stop, the rollout proof, and done-when.
- **§25 step 3:** the timed mirror stops on a team where save-push is live.
- **§28 step 3:** a row for the checkpoint's deadline: 10 minutes, after which the step does not advance.

## Why these points

- **tool-check** is where a lead's work is finished and starts waiting for the change reviewer and Kong, often for
  hours. It is the lead's hand-back, and Dan runs it mechanically.
- **join** is where the folder goes away, and where a rebase may have rewritten the tip since tool-check. The push
  runs before any ZIT lock, so a slow remote never holds a zone.
- **Removing a folder with unjoined work** is the one other place Dan itself could lose work.
- **Not the cut.** The folder holds no work yet, and making the remote a condition of starting would stop work on a
  network fault.
- **Not the squash or later steps.** Those are zone commits. Every joined request's tip is already on the remote,
  and the publish pushes the rest.
- **No new commit from Dan.** Dan's checkpoints push only the saved tip. An automatic commit would carry unsaved,
  unreviewed edits into the tree that tool-check and the reviewers judge.
- **One push per commit.** The checked commit is recorded, and a later checkpoint at the same tip pushes nothing
  (§1 principle 7, rule 10).
- **A rewrite Wuji made itself replaces the remote branch on a lease.** Without the lease, the first push after a
  join's rebase would be refused as diverged, and every rebased request would hold at its join.

## Open, for Bob

- **Q-dan-save-push-security.** On a public repository, a request that fixes an open security finding would be
  visible on the remote before the publish gate (rule 12). That gate is the one step meant to hold such a change
  back. The team builds to §32 as written meanwhile, and nothing rolls out before the proof.

## Amendment, 2026-12-23 13:30: Wuji's contract, the remote, and Orc-Dan's first trigger list

- **§32 step 1 follows Wuji's plan** (Orc-Wuji's reply to #20052). The call is `save-push "<sentence>" [--path]...
  --json`, with the actor as `save`'s. Exit 0 means the read-back holds the saved commit; exit 3 is refused (diverged
  or a remote hook); exit 5 is failed. A rewrite Wuji made is replaced under a lease. Dan reads Wuji's answer as Wuji
  publishes it.
  - Dropped from the first text: a form with no sentence, and Dan's own field names.
  - Dan never needs the no-sentence form, because it calls the verb only on a folder with no unsaved work. So the
    save makes no commit.
- **§32 step 2 no longer has Dan set `ccwuji init --remote` from `heads_remote`.**
  - That remote is also where Wuji publishes. Setting it would have moved a team's publish target, for example on a
    team whose origin is local (creator #45039).
  - `heads_remote` stays the checkpoint remote on Dan's side. Whether Wuji has a separate key for it is Wuji's
    design, on Bob's review list.
- **§32 step 3 now answers Orc-Dan's first trigger list** (#45021, set save-push #45028-45030, cut before §32
  existed):
  - **The cut is not a checkpoint.** A new folder holds no work.
  - **Join keeps its refusal of unsaved work.** A save at join would make a commit that tool-check never judged.
  - **There is no push inside join after the rebase.** That runs under the ZIT locks.
  - **There is no checkpoint before the squash.** Every carried request passed its join's checkpoint, so a second
    one guards against nothing.
  - **tool-check refuses unsaved work, as join does.** Its checkpoint and the folder-removal checkpoint stand.

## Amendment 2, 2026-12-23: names, the switch, the sweep, and the held delete

- **Wuji's outcome words stand** (Orc-Dan #45123, creator #45111; Wuji ADR 0128).
  - The words are `pushed`, `refused` (exit 3) and `failed` (exit 5), with a stage: `save`, `push`, `verify` or
    `verify-uncertain`.
  - The words §32 first gave, which shared's port took up (#45104), are dropped, because Wuji owns the verb.
  - The sentence is required, as Wuji has it (amendment 1).
  - Dan's fault line is `save-push-<outcome>-<stage>`. `save-push-timeout` is Dan's own, for its deadline.
- **The switch is `[v2] save_push = true`**, set by creator, with one reader in shared's runtime settings (loop #45092,
  #45117). `heads_remote` and `local_only` cannot say whether a team is switched.
- **The local sweep goes to cron on a switched team** (loop #45117). The mirror job also swept local landed branches.
  So `branches_swept_by_loop` answers false there, and cron's sweep takes them.
- **The remote delete is held for Bob** (creator #45112), and it covers both:
  - §32 step 6's delete of a published request's remote branch;
  - the sweep's remote deletes, `refs/backup` included.
- **Removals keep unsaved work** (creator #45112).
- **The checkpoint remote is on another machine**, checked per host (creator #45112).
- **The hooks support query is gone**, as Orc-Dan dropped it (#45087). A ccwuji without the verb refuses it itself.

## Amendment 3, 2026-12-23: the pinned contract

- **§32 step 1 follows Wuji commit `7b222596d`** (creator #45171; Orc-Dan #45185). It replaces amendment 2's outcome
  words and stage, which were the designer's reading of Wuji's plan and not Wuji's text. The pinned contract:
  - the sentence is optional, and with none the verb pushes the saved tip and lists the unsaved paths;
  - the fields are flat: `saved`, `commit`, `remote`, `ref`, `remote_commit`, `unsaved`, `kept`, `reason`;
  - exit 0 is `pushed` or `already-pushed`;
  - exit 2 is `no-remote`;
  - exit 3 is `remote-diverged` or `push-refused`;
  - exit 5 is `remote-unreachable`, `push-failed` or `check-mismatch`.

  No interface change is made without joint agreement.
- **Dan's mechanical calls pass no sentence,** on a clean folder only.
- **The fault line is `save-push-<outcome>`.**
- **§32 step 2.** Dan sets `ccwuji init --checkpoint-remote` from `heads_remote`, separate from Wuji's publish remote.
  The open question of one remote or two is settled by the pin.
- **The lesson.** Amendment 2 named outcome words that Wuji's text did not hold. The designer should read the
  provider's committed contract, or take creator's pin, before naming its words in Dan's spec.

## Amendment 4, 2026-12-23: the agents' text is for switched teams only (runtime #45264)

- **§32 step 5.** Role text names `save-push` only on a switched team. Elsewhere it keeps plain `save`.
  - Runtime found that the clause "tool-check's checkpoint tries again" was false on teams where Dan pushes nothing.
  - Runtime's pick gated that one clause. The designer gates the whole instruction instead: on an unswitched team,
    an agent's `save-push` would reach no checkpoint remote, or the wrong one.
- **§32 step 7.** The switch reader answers whether the team is switched in effect. That is `save_push = true` with a
  checkpoint remote, which is never `local_only` and never `heads_remote = "none"`. So no caller tests those keys a
  second time (house rule 1).

## Amendment 5, 2026-12-23: Bob's rulings on security routing and the remote branch's end

**Who decided:** Bob, relayed by Director-Dan (#45762, #45794, #45804). The designer wrote them into §32.

**Q-dan-save-push-security (the open item above):**
- Bob ruled that private remote routing is Dan 2.x scope only, and that Dan 1.x does not support it.
- §32 step 2 now says a request carrying an open security finding pushes to the same checkpoint remote as every
  other request.
- The designer's pick (b: send such work to the private omega mirror) was not taken for 1.x.

**The remote branch's end (§32 step 6, held since amendment 2):**
- Bob gave it to Wuji's tidy-up. Wuji tracks its own pushes, checks whether a deletion is safe, and returns success,
  or danger with warnings about checkpoints building up.
- Dan never deletes a remote checkpoint itself. Amendment 2's proposal, a delete through the heads reader at publish,
  is withdrawn.
- Bob added (#45804) that Dan is built on Wuji and may assume every Code Chi tool is present. So the tidy-up is a
  direct call through Dan's one Wuji port, made after each publish, with no optional path and no Dan fallback.
- A failed call (`tidy-up-failed`: no run, past the deadline, an exit outside the contract, unreadable output) is
  kept apart from Wuji's danger verdict (`tidy-up-danger`, carrying Wuji's warnings). Dan never overrides the danger
  verdict.
- The verb's contract is agreed directly between Designer-Wuji and Designer-Dan (creator #45821, superseding the
  creator route) and pinned as the save-push contract was. Its proposed safeguards (a verified landing, seven days,
  an unchanged tip) are for that review, not an approval to delete. Until it is pinned
  and proven against an isolated bare remote, Dan makes no tidy-up call, and no live cleanup runs.

**Why after each publish:** that is when requests' checkpoints become landed work. Wuji's safety check, not Dan, says
whether a branch is safe to delete, so a given-up request's only copy is Wuji's to protect.
