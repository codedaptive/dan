# Additions to codeteam-jj from the Gortex review (2026-11-28)

**Source.** Bob, through Bob-chat-session #20378: "Don't defer the action ... send the program's their updated
missions." The mission text is the "Dan (codeteam-jj)" and "Every tool: the tokens-saved line" sections of
`~/dev_docs/forge-design/gortex-review/MISSIONS-from-gortex-2026-11-28.md`. Gortex is github.com/zzet/gortex
(Apache-2.0), checked out at `~/devlop/3rdParty/gortex` (commit 69d71d8); every reference below is into that checkout.
We rebuild each design in our own code. Nothing is copied.

**Place in the plan.** These items are additions, not a new order of work, and the milestone order is unchanged.
- Item 1 rides milestone 6 (teams use Tessera, Code Chi Ting, as their code index), because it points agents at Ting.
  It is built on a team when milestone 6 starts there.
- Items 2, 3 and 4 are milestone 17. It starts now, beside the current milestone, and does not change it: in each
  lane's queue, milestone 12's orders go first.

## 1. A nudge from Read and Grep toward Ting
- **What it does.** A PreToolUse hook on `Read`, `Grep` and `Glob` runs in the sessions of a team whose code index is
  Ting. It counts the session's run of such calls on files Ting indexes. At the third call in a row, it answers once
  with a soft deny. The deny names the Ting call that answers the same need: one symbol's source, a context pack, or a
  search. The count then starts again, so the next call goes through. Any Ting call also resets the count.
- **Limits.** The hook never refuses two calls in a row. It never nudges on a file Ting does not index (docs, config,
  prose). When Ting cannot be reached, it does nothing. (Gortex: `internal/hooks/pretooluse.go` `adaptiveNudge`,
  `nudgeThreshold = 3`, :464-500.)
- **Not chosen.** Gortex's block on whole-file reads of indexed files: that is a refusal, and Bob asked for a nudge.
- **The shell-search hook.** The codegraph-first hook that stops a shell `rg` or `grep` for a code symbol stays as it
  is. Pointing it at Ting is part of milestone 6's agent-text work.
- **Done when:**
  - hook tests show that the third call in a row is nudged and the fourth goes through, that a Ting call resets the
    count, and that a call on a file Ting does not index is never nudged;
  - on the first milestone-6 team, the installed hooks include this one.

## 2. The charter shown again after compaction (charter Dan, "What it does" 5)
- **What it does.** When the designer's or the orchestrator's session starts again after a compaction (SessionStart
  with source `compact`), a hook adds the product's charter to the session's context. It uses SessionStart because
  Claude Code discards PreCompact output (Gortex `docs/onboarding.md`:150).
- **The charter's path.** The path is a setup value in the team's manifest, and so creator's. A team with no charter
  path gets nothing and no error. Other seats, and a session's first start, get nothing.
- **Files a hook reports as changed.** Where a hook reports a session's changed files, it names only the files that
  session wrote. A PreToolUse record of each Edit or Write target gives that list. Files it cannot attribute are
  listed apart, under their own heading, not dropped (Gortex `docs/onboarding.md`:151, `docs/features.md`:143).
- **Done when:**
  - hook tests show that a compact start shows the charter to the designer and to the orchestrator;
  - the same tests show that a first start and every other seat get nothing, and that a team with no charter path
    gets nothing and no error;
  - one codeteam-jj designer compaction shows the charter.

## 3. A process is stopped only after its identity is checked
- **What it does.** Every place the loop or the landing tools end a process records the process's identity when it
  starts it, beside the PID: the PID, the process's own start time as the operating system reports it (its birth
  token), and the lock it holds, if any. This covers the loop's kills of a session or runner, a session's idle exit,
  and a runner's restart.
- **The check before a signal.** Before sending a signal, the tool reads the PID's start time again and checks the
  lock. It signals only when both still match.
- **When the check fails.** A mismatch, a missing token or a lock now held by someone else sends no signal. The tool
  writes `unknown owner: <pid>` in its record, and leaves the process alone. It never stops a process on its PID
  alone, because a stale PID may belong to another process by then (Gortex `docs/daemon-shutdown.md`:65-67).
- **Typing into a session's pane.** The same check guards the keys the harness types into a session to stop, compact
  or resume it, starting with `/exit`, and every message it types into a pane (`prompt_transport`). The `/compact`,
  `/clear` and resume sends are messages, so they take the check too. Before it types, the harness checks two things.
  The process in the pane it types into must be the recorded PID, or a process in its process group. Its start time
  must match the recorded one. Otherwise nothing is typed and the record says `unknown owner`. The one exception is
  mail to a session started before this change: point 7 below.
- **Which record** (Coord-runtime #29319, from Kong on type-all-owner-check). A tool's record is where it keeps its
  state for the session: the loop's session record, and `codeteam-continue`'s entry in `continue-state.json`, beside
  the line in `continue.log`. A tool that keeps no state, such as `type-all`, prints the line, and the printed line is
  its record. A log line alone is not the record of a tool that keeps state. A state record says what is true now,
  so `codeteam-continue` clears the `unknown owner` mark from an agent's entry when a later check of that agent
  finds the recorded owner again (Coord-runtime #29650, from Kong on uynmnqpk). Its `continue.log` keeps the line.
  It checks an agent's owner only when it is about to type into it: after it has seen the error line, found no draft
  and stayed under its hourly cap. An agent those earlier tests stop is not checked, and its mark stays until a
  later check is made (Kong on ryvyuzmr, Orc-Codeteam-jj #29802).
- **Done when:** tests show that a PID reused by another process, so that the start time differs, is not signalled;
  that a matching process is signalled; that a record with no birth token is refused, with `unknown owner` in the
  record; that a message is not typed into a pane whose process fails the check; and that a session from before
  this change with no recorded identity gets its message, with a log line.

### How the loop applies it to herdr sessions

Points 2, 3 and 8 below are replaced by herdr-core §7 and §11.3 point 4 (2026-12-26). Once a seat runs in hc, the
loop reaches it only at its recorded terminal address, and a stop with no recorded address sends nothing, so no
identity gate, `identity_owed` record or back-off for a refused stop is kept. They stand here as the record of the
herdr design only.
1. **Reading identity.** `herdr agent get` gives the session's pane, and `herdr pane process-info` gives the pane's
   `foreground_process_group_id`. That id is the claude PID, because the launch script execs claude. When it equals
   the pane's `shell_pid`, the pane has no agent. The start time comes from libproc `proc_pidinfo`
   (`PROC_PIDTBSDINFO`) and is kept as seconds and microseconds.
2. **When identity is recorded.** Starting a session marks its record `identity_owed`.
   - The first loop tick that sees the session running records its PID and start time, but only when that process
     started at or after the record's `starting_at`.
   - A process born before the start is never recorded at that tick. Only the recovery in point 8 can adopt it.
   - A session not yet seen stays owed for up to `START_GRACE_S` (120 s).
3. **When it is checked.** Every stop, for every reason, checks identity before it sends any key, Esc included.
   - That covers a halt's mid-turn `/exit` and the Enter that answers its "Exit and stop tasks" prompt.
   - `confirm_exit` answers a pending stop whose check has already passed.
   - With no stop pending, `confirm_exit` may answer Claude's exit dialog with Stay, only after the same check
     passes. It sends nothing else.
4. **When the check fails.** Nothing is sent, and `unknown owner: <pid>` goes to the record and the log.
   `down --close` keeps the workspace if any of its stops was refused.
5. **No lock.** Neither a session nor the herdr server holds a lock the loop records, so for these the check is the
   PID and start time alone.
6. **The herdr server's job.** `ensure_server` boots out only a launchd job that `launchctl print` shows with no PID,
   and it prints the job again just before the bootout. A PID there then means `unknown owner: <pid>`, and no bootout.
   - The session's job under the old label prefix, `com.bob.` (SPEC-launchd-labels §3.1), takes the same check before
     it is retired. A PID there means `unknown owner: <pid>`: it is not booted out, its plist stays, and the server is
     not started.
7. **Sessions started before this change.** A record from before it has `starting_at` and no identity. It is adopted
   at a tick when its process started within `START_GRACE_S` after `starting_at`: the token is recorded, and the
   adoption is logged once. A record outside the grace, or with no `starting_at`, stays `unknown owner` and is never
   stopped, unless the recovery in point 8 adopts its process.
   - Its mail still goes through (Bob, 2026-11-30, Q-unrecorded-mail (b)). Every message, `/compact` included, is
     typed into its pane with a log line each time saying the session has no recorded identity.
   - The keys the loop sends only so that mail can be typed go with the mail: the Esc that takes the keyboard out of
     the background-tasks list, and the walk back to `main` through the agent list. They are sent after the mail's
     own check, so they reach such a session too.
   - Every other key keeps the strict check, so none reaches such a session: a stop's keys (point 3), Stay, and the
     No to a permission question (SPEC-permission-prompt-2026-11-30).
   - From the session's next start it is recorded and guarded like any other.
   - Publishing this change restarts no session.
   - The exception covers only these records from before the change. A session started after it whose identity
     was not recorded (point 2) gets no mail.
8. **Recovering an unknown owner** (creator #30513, required, Bob-approved; Orc-Dan #30577). A seat's identity can
   refuse every delivery and stop for hours while its live process is the seat's own Claude Code. On 2026-12-10 two
   seats' records held identities from a start whose processes never took the panes; the live sessions were born
   earlier, and the loop refused them for 11 hours without telling anyone. So:
   - **When.** Once a seat herdr shows running has been `unknown owner` for `UNKNOWN_OWNER_RECOVER_S` (600 s), the
     loop reads its pane's foreground process once for that episode.
   - **Adopt.** It adopts the process, recording its PID and start time, when its command line shows it is this
     seat's Claude Code. The program must be `claude`, with a known PID and start time, run with `--session-id` or
     `--resume` naming the seat's current or an earlier session id, or with `--name` naming the seat. The process's
     birth may be before the seat's recorded start: that is the case this recovery exists for. The adoption clears
     the unknown owner and is logged once, naming the flag that matched.
   - **Otherwise, tell.** A process that does not match is left alone. The orchestrator gets one NOTE and the creator
     one, saying how long the owner has been unknown and how to look at the pane. Neither goes to the orchestrator
     about itself.
   - **Why this is safe.** The check in "When the check fails" exists because a PID alone may belong to another
     process. Here the loop does not act on a stored PID: it reads the process now in the seat's own pane and ties
     it to the seat by its command line. No signal or key goes to a process that does not match.
   - **Status** shows `unknown owner`, not `idle`, while the episode lasts, and a refused stop is retried with a back
     off, not every tick.
9. **Tests.** `v2/tests/test_scheduler_kill_by_identity.py` and `v2/tests/test_herdr_process_birth.py`, with the
   integration marker. Loop owns only the files listed by name under `v2/tests/integration/`, so these sit in
   `v2/tests/`.
10. **Not chosen for reading identity:** `ps -o lstart`, `sysctl kinfo_proc`, the process name, the pane's
   `shell_pid`, and psutil.

## 4. Tokens saved: agent sessions only
- **The writers' rule.** Each tool keeps this rule (Gortex `internal/mcp/savings_retrieval.go`, `docs/savings.md`):
  - a file's baseline is credited once per session;
  - at most 8 files count per call;
  - the baseline is the files the agent would have read without the tool, not the whole repository;
  - no line is written when no agent session called, that is when `CODETEAM_SESSION` is unset.
- **The new key.** A savings line gains the key `session`: the `CODETEAM_SESSION` value of the session that called
  (SPEC-deck-savings, Source).
- **The deck's total.** The deck totals only lines whose `session` is a non-empty string, and skips every other line.
  Lines written before the tools adopted the rule are therefore left out. That is the point: they were counted
  without it.
- **Done when:**
  - deck tests show that a line with no `session` key, or with an empty one, is skipped;
  - the panel's total, on a sample of real lines, counts only lines with a session;
  - Orc-Codeteam-jj has sent the key and the writers' rule to the orchestrators of the tools that write savings lines
    (ts, cctao, ccwuji), as #6602 sent the line shape.

## Waiting on Bob, not in this file
Edit by symbol (`edit_symbol`, `batch_edit`) is the missions file's open question, about Ting's charter. It is not
codeteam-jj's to build.
