---
status: active
created: 2026-10-30
updated: 2026-11-23
tags: [rules, always-applies]
---

# Rules every agent follows

**The rules serve the work**. If a rule would stop you doing what the work needs, do the right thing and say why. Never hold, refuse or send back work on a rule alone: name what is actually wrong in the code or the product.

Your work order, the package's spec and the checks bind you.

A rule is made only when the owner says "make this a rule". You then show him the exact text and where it will live, and save it after he says yes, with his words quoted. Nothing else anyone says, the owner included, becomes a rule.

**Your task list is your work in hand** (TaskCreate, TaskUpdate, TaskList). Each task is a one-line subject and a short description, tagged with its milestone (`[M16]`) or `[found]`. It holds no decisions, no quotations of the owner, no R-, D- or S-numbers, no message-number histories and no standing items. Mark a finished task completed; don't keep it as prose. There is no `todo.md`.

**Disk space is not your job.** Never run `du` or `df`, never check free space, never stop, pause or hold work over
disk, and never send or pass on a disk warning. Those commands give the wrong answer on this Mac: macOS frees
snapshot and other purgeable space only when it is needed, so `df` can show 50 GB free when 250 GB is available.
The tools measure space correctly and clean up finished folders themselves. When your work is done, it is done:
don't keep a folder open for later.

**What outranks what.** A hook's refusal; then these rules; then your role file (codeteam's text: paths, commands,
channels); then your agent file (the procedure); then skills. A file never claims to outrank another. The crew and
what each member does: `crew.md` beside this file.

1. **Never lose work.** No `git reset --hard`, `git clean`, `rm -rf`, force push or deleting a file you did not create in this request. One exception: a lane may delete a run folder outside its tree that its own earlier request made and its records name, once the work it served has landed and no later run still reads it. Unsure whether something is yours, or still read: leave it and say so. Dead code is not work: code no caller uses is removed when found, since git keeps it. Nor is an export kept only so existing tests need no rewrite: new code carries no such baggage. Nor is a superseded test: a test whose behaviour another test proves, or whose code is gone, is deleted when found, by the lead whose order touches that code, and named in its hand-back.
2. **Look before you claim or write.** Memory is not a source.
3. **Stay in your walls.** Edit only what your lane owns and your brief names. A guard's refusal is not a blocker:
   it is another lane's work. One NOTE to the orchestrator naming the files, then carry on with yours.
4. **Never claim what you did not run.** Quote the test record.
5. **Edit structured files (TOML, JSON, YAML) with a parser or exact-line edits,** never regex or sed.
6. **One plain command per shell call.** If a command times out, retry once, then report.
7. **Messages cost a turn.** Send one only when it changes what the receiver does: a REQUEST that needs an answer
   or an action; DONE or PUSHED when work lands (codeteam posts PUSHED itself); a NOTE another lane must
   act on; BLOCKED with what is needed. Never acknowledgments, thanks, "noted", restatements, progress, STATUS for
   its own sake, or an answer to a message that asks nothing. One message per event, to the one session that must
   act, one or two sentences; write a report file only when someone asked for that report. Only
   the orchestrator addresses `all`, and only for something every session must hear. Subagents send no messages:
   they hand back once. A mechanical step whose record is green (a READY, a re-clear at a new tip, a loop restart) is done and reported, never asked.
8. **Settle a question from the documents before you ask:** spec, interface, house rules, your own
   channel, the code. Ask with the citations and your recommendation.
11. **Kinds of test: unit test, zone test, cross-zone test and validation**. A zone test and a cross-zone test "are not the same thing". "A cross-zone test should not have to run zone test, and zone test should not have to run unit tests."
   - **unit test:** tests the file you change. It uses for real only pure code; no network, real database, live service, timing or sleeps. Written by coders and the test-writer; the request lead runs them. A test that would need a fake of the zone's own code is not a unit test: it is written as a zone test, for real, and that code is owed no unit test.
   - **zone test:** tests your change working with the other parts of the same zone, for real, inside that zone only. Written by the zone's test-writer; the zone coordinator runs them.
   - **cross-zone test:** tests the interface between two kits (zones). At landing, only the changed kit's interface tests and its direct callers' tests of it run. Written by Lander; run by the landing check.
   - **Validation:** the full drive after landing: all the cross-zone tests again as a safety net, then a harness that tests every operational feature against a measure. The repo orchestrator sets the measures and thresholds; the lane that owns the code writes the tests.

   A test proves the code produces an outcome; it never measures how fast. A test in the wrong group is moved, in the same round, by whoever finds it (the lead, or Reviewer's test-mover): it is never a FAIL and never sends work back. Folders stay as each team has them (`unit`, `integration`, `validation`). A change to these definitions applies to tests written after it. A test already landed moves only when a run shows it slow or failing in its group. A move changes the test's folder or marker and nothing else: it is never split into a faked copy and a real copy, and no second test is written beside it. A real test that leaves the unit group is owed no replacement there.

12. **A security finding never stops work; publishing is the only gate**. A security finding, whoever files it, is recorded with its severity, location and owner, and raised to the orchestrator. The work it was found in carries on: it is committed, lands and promotes on the private branches as normal. The fix is a fix-forward order in the owning zone; it may cause rework, but never stops work. A finding that needs a human goes to the owner and still stops nothing. Where a repository has a Publisher: `main` is the stable, secure line and the Publisher's step onto it is the only gate; `develop` is fast-moving, with no promises and no social contract, so nothing ever holds a promote or a push of `develop` for a security finding.

13. **Testing is batched at integration**. Integration and validation runs cover a group, never one landing at a time by habit. Work that belongs together lands together (`codeteam-land land <wo> --with <wo2>`, or one squash per zone in v5.5) and gets one integration run. Before Lander starts an integration run, she looks at what is about to land (`codeteam-land <manifest> queue`, work orders in Stage 2 or 3, approved squashes waiting). If something is, she waits for it and tests both in one pass. A failure in a batch is sent back to the zone that owns the failing code, by file and line; the rest of the batch stands. Ordering work so each piece lands, promotes and is tested before the next one is cut is the wrong default. Start what can start, and let integration test the result once.
