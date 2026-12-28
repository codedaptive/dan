# 2029: the spec makes no backward-compatibility promises

- **Status:** accepted. The code that carried these promises is removed in orders the orchestrator runs.
- **Date:** 2026-12-24
- **Who decided:** Bob, via creator #5737 and Orc #5743: Code Chi has no backward-compatibility requirement for now,
  in active and planned work. The designer folded it into the spec, with Director-Dan2x #5754 naming herdr-core §10.5
  and Orc #5770 finding no team on v5.4.

## What changed in the spec

- **herdr-core §10.5.** `codeteam2 handoff --read` no longer imports a seat's old `ledger/reports/handoff.md` when the
  port holds no handoff for it. The old file is not read, imported or deleted.
- **herdr-core §10.7 item 3, §10.8.2, §10.8.3 and §10.8.5 test 4.** The import is gone from each. The zone guard still
  protects the old file, since it still holds an earlier handoff. Test 4 now proves that a read leaves the old file
  unchanged and finds no handoff in it.
- **herdr-core §10.4, "A handoff carries when it was written".** The files adapter no longer reads a date-only first
  line as 00:00:00. It reads only the UTC time form it writes, and any other first line fails the read and names the
  file. The test that proved the date-only read goes. (Orc #6343, shared #6339, Kong sev 2.) The moot adapter's
  `next_fact_time` follows the same rule: a fact time with no time of day is no longer read as 00:00:00, and the
  write fails naming the fact (Orc #6528, shared #6521).
- **SPEC v5.5 §4 step 1, §4 step 5 and §8 step 6** (land's ff-v54-removal, Orc #6433). The landing tool's migration
  cut is gone. That cut was the v2-to-v5 move, which brought back work taken off exchange and archived old stashes,
  so it existed only for an earlier version. Kong's own doc and comment fixes go through his fold (§11), and the v5.4
  `doc-fix` command goes, since nothing on v5.5 writes the queue entry it reads.
- **SPEC v5.5, "Words people read" item 4.** A command renamed to a descriptive name keeps no alias for its old
  spelling. Its current callers move to the new name in the same batch.
- **SPEC v5.5, "Switching the flow on", Stage 6 step 7, the Status line and the worktree-order note.** v5.4 is gone.
  `[land] enabled = true` runs this flow, and there is no other. The `[land]` key `v55` is read no more, and creator
  takes it out of every running team's manifest in the same batch as the code. Kong's review of a team's v5.4 backlog
  at its move to v5.5 (`finding v54-backlog-<zone>`) goes with it. Lines that cite v5.4 as the source of a rule stay
  as history.

## Why

- **Bob's decision.** Scope that exists only for compatibility is dropped: no legacy aliases, fallbacks, migrations,
  or tests that exist only to support earlier versions. When an interface changes, its current callers are moved
  through the orchestrator.
- **The import served only the switch.** It made sure that a seat compacting right after the switch to the port did
  not start cold. The switch was made on 2026-12-22, and no current reader needs it.
- **No team runs v5.4.** Every manifest in `team-dan/design/dan/teams` and in each team folder has `v55 = true`
  (Orc #5770), so the v5.4 path served only a team that might come back to it.
- **Data and access stay as they were.** Bob's decision does not authorize deleting data, so the old files stay. The
  guard keeps another seat from reading one around `handoff`'s access settings.

## Option not taken

- **Keep the import until every seat has written a handoff through the port.** It would keep code, a contract row,
  and an access rule alive only for an earlier version. A concrete need for it goes to Bob through the orchestrator.

## Amendment 1 (2026-12-28, Bob: question `cutover-handoff-carry`, option A; creator #15724)

One exception to "nothing is imported": at cutover, `ccdan init` imports each 1.x seat's handoff into 2.x's handoff
store, once (herdr-core §15.10 item 2). After the import, 2.x uses only its own records. There is no ongoing 1.x
reader and no fallback, and the trial (herdr-core §16.7) checks both.

## Amendment 2 (2026-12-28, Designer-Dan2x on Orc-Dan2x #18276/#18304, trial F1)

herdr-core §15.10 item 2: a seat reading or writing its own handoff never depends on `[memory.policy]`. A handoff that
cannot be carried no longer lets init continue: init reports every seat that failed, then refuses the team, and
`check-team` refuses a team whose seats cannot read their handoffs. Why: the §16.7 trial showed a missing
`[memory.policy]` refused every handoff verb, so a team started with handoffs no seat could read.

Follow-up (2026-12-28, Kong on ylntlnox via Orc-Dan2x #18330): herdr-core §10.8.3 and §10.8.6 now state the same
exception, so no section still says a missing `[memory.policy]` refuses a seat's own handoff.

Follow-up 2 (2026-12-28, shared squash lypozxvo via Orc-Dan2x #18404): §10.8.3 narrows the exception to what was
built (scope `repo`, no subagent, only when the policy is missing or broken; a present policy still governs the own
handoff) and promises the `handoff_readable` port that init's carry and `check-team` call.
