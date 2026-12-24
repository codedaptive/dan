# 0172: the 12-22 folds, part 2: gates, one-way holds, v5.4 gone, the mirror keys, tab groups and stops

- **Status:** accepted. The tab groups (loop's herdr-tab-groups, #42264), the hung-lock age (zonetool) and the v5.4
  refusal (runtime, land) are built or ordered; the rest is the code as built. ADR 0181 replaces the wide run for an
  unreadable `Cargo.lock`: that change is unplaced, and Orc names its reach.
- **Date:** 2026-12-22
- **Who decided:** Bob for the tab groups (creator #42261) and the Jin lanes (jin-team-lanes, 2026-12-20). The
  designer made the other calls, answering the floor (Designer-Dan #40789, #40846, #40919, #40923, #41047, #41085,
  #41140, #41246, #41263, #41501, #42236, #42266, #42789; and #40536, #40760, #40826 on the mirror).

## What changed in the spec

SPEC v5.5:
- **§6 steps 2 and 4.** For a set member, G4 runs on the partner merge (a cross-reference to §17 step 4). A squash
  takes G4's pass only while it stands at the zone's tip; otherwise the ZITs run again first.
- **§8 step 1, one way only.** A member that leaves at G6, G7 or G8 takes out every member that depends on it (its
  set partners, each squash cut `--with` it), transitively, and never the head it was cut on.
- **§8 step 1, a record that loses members.** The record over the rest drops the old G7 evidence and waits for its
  own `g7-run`; nothing is trimmed under a live G7 (land's backout-clears-record, fbdfbef72).
- **§8 step 2.** A `Cargo.lock` that cannot be read runs wide as a tool fault, never as no reach.
- **§8 step 4.** When ccwuji's refusal reports no found position, integration goes back to the recorded base.
- **§10 step 2.** A hand `validate-run` only reports, exit 0.
- **§10 step 3.** A G9 that selects nothing records no checks: neither a failure nor a pass.
- **§11.** v5.4 landing no longer exists: `v55 = false` is refused at load, exit 5. It replaces ADR 0155's keep.
- **§11, the base run.** Only the files of the failing tests run on the base, at G7 and at G4's base check.
- **§25.** The installer and `init` offer no `origin` for the mirror. `none` turns either key off. An unknown
  remote name (`INVALID_MIRROR`) and a bare relative path are refused. `branch_refs` reads `heads_remote` through the
  one reader. The stale "Old keys" mapping to `origin` goes.
- **§27 step 6.** The tabs are `Leads`, `Orc`, `Staff`, `Team` and one per lane, by role or agent. It replaces ADR
  0168.
- **§28 step 4.** A lasting record carries no pid. A landing command stopped by SIGTERM or SIGHUP restores its trees
  and records and exits 128 plus the signal.
- **§28 step 6.** The Jin lanes replace the dev share of ccjin slots.

zone/docs/SPEC.md:
- **The hourly sweep.** A signal to `queue-run` is not a step that dies: it stops the sweep, exit 128 plus the
  signal, with no `kept` line.
- **A hung runner.** A held lock with no beat is hung once the lock, not the waiter's wait, is older than
  `CODETEAM_BUILDQ_STALE`.

ADRs 0147, 0155 and 0168 get status lines naming what replaced them.

## Why

- **One definition, read in one place (house rule 1).** A hung lock timed per waiter gave each waiter its own
  answer. Each mirror key now has one reader and one off value.
- **No false greens.** A squash of code G4 never saw, a tree G7 never tested and an unreadable lock read as "no
  reach" would each pass untested work. Each now runs again or runs wide.
- **No false stops, and no lost work.** A held member takes out only what depends on it. A hand validation of a
  tip the runner already validates checks the same inputs again (global rule 10). A stop that restores the trees and
  records loses nothing, and a pass that ignored a signal could not be stopped.
- **Dead paths go.** v5.4 landing, the dev share of ccjin slots and the `origin` mirror mapping have no live
  readers.

## Left open, for the next fold

- The zone spec: the guard list (`cargo publish`, global and system git config, a shell reading stdin, `ssh host sh
  -s` only for a remote, Kong's and Docs' config include), the clear-hint and DIR-group items, the `REFUSED:` prefix
  contract, zit's exits, the published line's `g7_result` and `result_ids`, a busy pass keeping status, carry then
  join, `tests-for`, the `[job_env]` key and its rows, and the G8 by-hand line (whether `--require-publish` takes
  `g7-passed` on a ccjin team: land to confirm).
- `zone/docs/build-queue.md`: jin-team-lanes in full and the runner's exit line.
- SPEC-permission-prompt 1.3, and the mail spec's outbox (one forward route, queued notes, a fault line per entry,
  the 24 h cap, logging on delivery).
- Folder removal at the nightly sweep, the free-space alarm folded into `disk_warning`, land's Ting branch, the
  §27 patrol lines (REBASED, OLD LEAD, `restart_marked_at`) and §9.2's `after-publish --move`: their homes are zone
  docs, or their wording needs the request text again.
