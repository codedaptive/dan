# 2044: the Director's reports

- **Status:** accepted.
- **Date:** 2026-12-25
- **Who decided:** Bob, live in Dan 1.x as hotfix `ae9be9f66` ("Allow Directors to file Moot reports with a private
  Markdown fallback"); carried into Dan 2.x by creator #9050. The designer wrote it into the spec.

## What changed in the spec

- **herdr-core §14, new.** The Director files each requested report in MOOT first and reads it back. It writes a
  Markdown file in its own ledger only during a MOOT outage or after a failed write, through
  `codeteam2 say ... REPORT`. The guard lets through only those two writes. The role text carries the rule through
  regeneration, new seats and upgrades.

## Why

- A Director that may keep no files cannot hand Bob a report that outlives its conversation. MOOT is the team's memory,
  so the report goes there first, and the read-back proves it landed.
- The fallback keeps a report from being lost when MOOT is down. It writes only into the Director's own ledger,
  as a new file read back, so it cannot overwrite or reach anything else.
- Dan 2.x had none of this: no `REPORT` kind, no Director exception in the guard, and no Director role template of
  its own. Writing it down makes it the port's target.

## Options not taken

- **The Markdown file always, MOOT never.** Reports would then live only on one Mac's disk, outside the team's memory.

## Amendment 1 (2026-12-25): what else the Director's guard lets through

- **Who decided:** the designer, answering hooks' port-director-reports and Kong's question as Orc #9295 brought it.
- **What changed in the spec:** herdr-core §14 "The guard" no longer reads as if the two report writes were the
  Director's only writes. The guard also lets through what the memory verb table (§10.8.3) grants the Director
  (`moot_write_journal`, `moot_file_fact`, `moot_retire_fact`, the `codeteam-question` writes), by the same memory
  check as any seat, and the Director's own mail. Nothing else that writes gets through.
- **Why:** Bob's rule keeps the Director's source and project files read-only. It never took away the Director's
  journal, its decision facts or its questions for Bob, which §10.8.3 grants and which carry its work across
  sessions. Two lines in one spec saying different things is a fault; the table holds.
- **The memory check:** the two report writes are §14's own grant. The table's writes pass the memory check as any
  seat's do, so the Director gets no memory access the table does not give it.
- **Option not taken:** only the two report writes. The Director could then keep no journal, file no decision and
  ask Bob nothing, and the table would be wrong.

## Amendment 2 (2026-12-25): how far up the no-symlink rule reaches

- **Who decided:** the designer, answering loop's director-reports-loop as Orc #9326 brought it.
- **What changed in the spec:** herdr-core §14's fallback refuses a symlink from the team root down (the root itself,
  `design`, the Director's folder, `ledger`, `reports`), and follows the folders above the root as they are.
- **Why:** the rule stops a link inside the team's tree from sending the report somewhere else. The folders above the
  root are the machine's own setup, which no seat writes, and a linked `~/devlop` is an ordinary choice there. Hotfix
  `ae9be9f66` opens the root and each folder below it with no-follow and nothing above it, so 2.x matches 1.x.

## Amendment 3 (2026-12-25): the task list, and who checks codeteam-question

- **Who decided:** the designer, on hooks' port-director-reports as Orc #9362 brought it.
- **What changed in the spec:** herdr-core §14 "The guard" names the session's own task list (`TaskCreate`,
  `TaskUpdate`) as let through, and says the `codeteam-question` command's own access check decides its writes, not
  the guard.
- **Why:** every seat keeps its task list by the team's rules, and it writes nothing outside the session, so it is
  not a write the read-only rule meant to stop. The access check for questions already lives in the command
  (§10.8.3's row), and the guard checking it again would be a second copy of one rule.

## Amendment 4 (2026-12-25): the Director's includes

- **Who decided:** Dan 1.x's Director seat (`e1c24cd97`) built it; the designer wrote it into the 2.x spec on loop's
  director-reports-loop-2 as Orc #9425 brought it.
- **What changed in the spec:** herdr-core §14 gains "The Director's folder and its includes". A Director's folder gets
  the external-includes approval only when every `@` import in its `CLAUDE.md` resolves inside
  `<root>/team/claude/rules`; otherwise the approval is withheld or cleared, and one line names the import. Runtime's
  Director seat is the one writer of that flag; `approve_dirs` and `init` give the folder its trust entry alone.
- **Why:** a read-only seat that loads files from outside the team's rules could be steered by text nobody reviewed.
  One writer for the flag keeps `team up` from undoing the Director seat's decision, as loop found it would.
- **Option not taken:** withhold the includes from every Director folder. The team's own rules come in through those
  imports, and the Director needs them.

## Amendment 5 (2026-12-25): whom the Director's mail may reach

- **Who decided:** the designer, on Kong #9883 as Orc #9886 brought it.
- **What changed in the spec:** herdr-core §14 "The guard" names the recipients of the Director's own mail: the team's
  orchestrator, its designer, `creator`, `codeteam` and the team's users, sent under its own session and manifest.
  Mail to `all`, to a lane or other seat, on a `link:` channel, or from an external assistant is refused. This is what
  hooks' `director_command.py` already allows.
- **Why:** the Director works for the workshop. Its answers go to Bob, the designer and the orchestrator, and process
  findings to creator. Mail straight to a lane would steer the floor around the orchestrator, and `all` would reach
  every seat at once.
- **Option not taken:** widen the guard to any seat. Nothing the Director does needs it, and it would give a
  read-only seat a way to direct work.

## Amendment 6 (2026-12-25): the includes check reads the Director's own CLAUDE.md only

- **Who decided:** the designer, on Kong's question from runtime's svtxstpw fix as Orc #10084 brought it, taking
  Orc's pick (a).
- **What changed in the spec:** herdr-core §14 "The Director's folder and its includes" says the check reads the
  Director's own `CLAUDE.md` only, not the imports inside the rules files it reaches.
- **Why:** the boundary is `<root>/team/claude/rules`, and every file inside it is a workshop file. The guard keeps
  floor agents out of those files, and they change only through the designer on Bob's word. An import inside one is
  the workshop's choice, made in the same file it governs. Checking again inside would police the workshop's own
  files.
- **Option not taken:** check imports recursively through each rules file. It adds a parser for a case only the
  workshop can create, and it would refuse a rules import the workshop chose on purpose.

## Amendment 7 (2026-12-25): an import that cannot be resolved withholds, never raises

- **Who decided:** the designer, on Kong's question on sslwpmuw (#10711) as Orc #10716 brought it.
- **What changed in the spec:** herdr-core §14 "The Director's folder and its includes" treats an import whose path
  cannot be resolved as it treats one outside the rules folder: approval is withheld, and cleared if it was set, with
  one line naming the Director and the import. The check never raises, and goes on to the other Directors. The text
  "raises an error" came in through the docs seat's docs-follow-220 (`e2d326b29`), describing the code as it stood;
  no decision made it.
- **Why:** a raise stops the pass part-way, so a Director whose flag was already set keeps it, and the read-only seat
  loads text from outside the team's rules: the check fails open. Withholding fails closed and leaves the seat
  running on the team's own rules. Shared's seat-director-includes builds the check once, in `dan.seat`, to this
  text.
- **Option not taken:** raise and stop. It turns a bad import line in one Director's file into a stopped seat start,
  and leaves the flag as it was.

## Amendment 8 (2026-12-25): every start runs the one check

- **Who decided:** the designer, on security finding mksotomu#1 and loop's ff-director-start-trust plan as Orc #10765
  brought them.
- **What changed in the spec:** herdr-core §14 says the Director seat's check (`dan.seat`) is the only code that sets or
  clears the includes flag, and every path that starts a Director, loop's start and restart included, runs that check
  first and writes no flag itself.
- **Why:** a restart that skipped the check could start a Director under an approval set before its `CLAUDE.md`
  changed. Having loop clear the flag itself would make a second writer, the case amendment 4 closed. Running the one
  check at every start clears a stale approval and keeps one writer.
- **Option not taken:** loop's start withholds or clears the flag on its own. That is a second copy of the rule.

## Amendment 9 (2026-12-26): the mail refusal and task list say what the guard does

- **Who decided:** the designer, on Kong's nsoowusx review (#10537) and finding nsoowusx#1 as Orc #10804 brought them.
- **What changed in the spec:** herdr-core §14 "The guard" says a Director message is refused whole when any
  recipient is `all`, a lane or another seat, or when it is sent on a `link:` channel or on an external assistant's
  channel. Amendment 5's "from an external assistant" named the sender, but the check reads the channel. The
  session's own task list is named as all four tools: `TaskCreate`, `TaskUpdate`, `TaskList` and `TaskGet`. The
  unreadable-manifest rule is cited as SPEC v5.5 §11, where it sits.
- **Why:** hooks' `director_command.py` refuses by channel and needs every recipient allowed, and the hooks allow-list
  and SPEC v5.5 §11 name four task tools. The text now says what the code and the other spec already do; no rule
  changed.
