# 0267: A Director files its reports in MOOT, with a fallback file in its own ledger

- **Status:** accepted. Creator's live hotfix ae9be9f66 runs it on every host (bundle
  `team-dan/creator/dan-hotfixes/director-reports.bundle`). Runtime's Director role update landed in
  lrypynrzkvzqtqxnswrxwxsrluxprrwv, and the maintained loop's report fallback landed in
  nrvryozpyuzmollupvwummxpxwkxmlmy. These squashes do not establish the required real report and fallback read-backs.
- **Date:** 2026-12-25
- **Who decided:** Bob, through his Director report rule as creator carried it (#54338): "Persist explicit Moot report
  filing and readback, Markdown fallback in own ledger/reports only during Moot outage or failed write. Keep source
  read-only. Ensure role regeneration, new seats and upgrades retain this. Verify a real report and fallback before
  marking done." The designer wrote it into the spec.

## What changed in the spec

SPEC v5.5 §27:

1. **Step 2, a new reports bullet.**
   - A requested report is one MOOT memory at `directors/<team>/reports/<slug>`, holding the full Markdown. It is read
     back with `moot_memory_get`, and its ID goes with the reply. An uncertain write is looked up before it is tried
     again.
   - Only when MOOT is down or the write fails is a new Markdown file saved in the Director's own `ledger/reports`,
     through `codeteam2 say <manifest> reports <Director> REPORT <file>.md '<report>'`. That command sends no mail, and
     it writes only a new plain `.md` file in that one folder, with no links followed. Only the team's own Director
     may run it, and it reads the file back.
   - Everything else stays read-only.
2. **Step 3.** Filing a report memory and the fallback are allowed. The refusals of file writes and of MOOT memory
   writes now name those two as the exceptions.
3. **Step 7, done when.** Role rendering, a new seat and an upgrade all carry the rule. A real report and a real
   fallback have each been written and read back.

## Why

- **A report in mail or conversation is lost at compaction.** A MOOT memory is where the team's records already live
  (§16), and reading it back proves the record exists before the Director says so.
- **The old text forbade both halves.** Step 3 refused every MOOT memory write and every file write, so a Director
  asked for a report had nowhere to keep it. The exceptions are narrow: one MOOT location, and one folder that only
  the seat itself writes.
- **The fallback is tightly limited** because the seat is read-only by design (Bob, creator #36193). New file only,
  one folder, no links followed, own Director only. The seat still cannot touch source or project files.

## Options not taken

- **A Markdown file always, MOOT never.** Bob named MOOT first, and a file in a ledger is not shared with the
  other seats.
- **Any MOOT memory write.** That would undo step 3's read-only limit for everything but reports.

## Amendment 1 (2026-12-25): codeteam say takes the REPORT form too

- **Who decided:** the designer, on Orc-Dan #55517, from Kong's lrypynrz#7.
- **What changed (SPEC v5.5 §27 step 2, the fallback).** `codeteam say` takes the same REPORT form as
  `codeteam2 say`. It hands the report to the same writer before any other step, so the file is written the same
  way whichever command the Director's text uses.
- **Why.** Runtime built it this way (`say.py`, the REPORT branch before any routing), and Nagatha's integration
  test proves the hand-off end to end. The spec named only `codeteam2 say`, so a reader could think the v1 command
  refuses REPORT or writes the file its own way. It does neither.
