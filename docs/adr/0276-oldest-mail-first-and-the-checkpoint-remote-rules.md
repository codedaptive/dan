# 0276: the loop delivers the oldest mail first, and the checkpoint remote rules creator listed

- **Status:** accepted. The loop and the save-push callers (shared, land, runtime) build it.
- **Date:** 2026-12-25
- **Who decided:** the designer, on creator #55733 (to Designer-Dan and Orc-Dan), which Orc-Dan routed to land and
  runtime as checkpoint-reconcile (#55738, #55739).

## What changed in the spec (SPEC v5.5)

1. **§28 step 10, new: the loop delivers the oldest mail first.** Each tick's deliveries go in the order of each
   session's oldest waiting message, oldest first, never in manifest order. No seat has priority, the orchestrator
   included. The old step 10 ("Done when") is now step 11, and gains the row for this.
2. **§32 step 2: a remote name the repository does not have is not a checkpoint remote.** It is refused the same way
   as a local path, with one fault line, and no `save-push` is called.
3. **§32 step 4: a held lock is waited on inside the deadline, and no failure is silent.** The checkpoint waits for
   Wuji's folders lock only within its own 10 minutes, never in a retry loop of Dan's. Every outcome other than
   `pushed` or `already-pushed` is printed and logged, and nothing removes a folder or closes a request on a push
   that was not read back.
4. **§32 step 7: the switch reader rules out a checkpoint remote that is not on another machine.** A local path, a
   `file://` URL or a missing remote name answers not switched, with step 2's fault line.
5. **§32 step 8: proven means with the real `ccwuji`.** A row run against a stand-in proves Dan's side only, and no
   seat reports a checkpoint path verified until it has run against the installed `ccwuji`.

## Why

- **Oldest mail first.** The loop acts once per fresh observation, so one delivery ends a tick's acting. `plan` then
  listed deliveries in manifest order (`lib/dan/scheduler/plan.py`, the deliveries loop over `kinds`). A seat listed
  early that has new mail at every tick, usually the orchestrator, was served at every tick, and lanes listed after it
  waited. Creator saw Land and Shared wait over 30 minutes while the orchestrator was served first. Lane wakes already
  go by oldest mail, so deliveries now follow the same rule. Nothing about who may be prompted changes, only the
  order.
- **The missing remote.** ADR 0275 already sorts the zone push's `heads_remote` this way: a configured remote, then a
  URL, then a local path, then a missing remote. A checkpoint call that goes ahead with a remote name the repository
  lacks can only fail at Wuji, after the step has started. Land's own reconcile found that gap
  (`save_push_remote.py:17-18`, no test row).
- **The switch reader.** Land refused a local checkpoint remote while shared's reader called the team switched, so
  runtime told agents to `save-push` to a remote land would not push to (FIX-FORWARD vmnkkuot#201, sev 1). Step 2
  already said a local remote is not a checkpoint remote, but step 7 named only `local_only` and
  `heads_remote = "none"`. Naming every case in the one reader gives land, the loop and runtime the same answer.
- **Bounded lock waits.** §28 step 3 gives a required checkpoint 10 minutes. A retry loop around a held lock would
  either outlast that deadline or hide it. Waiting inside the deadline keeps the one limit.
- **No silent failure, no cleanup on an unverified push.** These restate §32 step 4 and §5 step 6 (ADR 0275) in one
  place, because creator asked for both and a reader of §32 alone would not find the second.
- **Real Wuji.** Land's reconcile ran against its stand-in (`ccwuji_save_push_standin.py`) because Wuji's source was not
  on the machine. A stand-in can agree with Dan and still differ from Wuji, so a claim of verified needs the real one.

## Not changed

- **Reusing a set check after a rebase** (creator #55733, from Orc-Jin #34245). SPEC v5.5 §17 step 4 already keys
  each set row by the whole composition: the composed tree and every source's own patch, with the rule digest and
  cctao version. A new commit over the same trees keeps the rows, and any changed tree voids them. A source's own
  files alone never decide it. Land's fix-forward set-reuse-full-composition brings the code to that text.
