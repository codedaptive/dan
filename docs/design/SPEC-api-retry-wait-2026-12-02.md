# A session stuck in Claude Code's API retry wait (2026-12-02)

**Source.** Creator #23781 (2026-12-02 10:59, the mail watch acting for creator while Bob is away; required,
throughput). It builds Bob's order of 2026-11-19 to the old production team, after an outage of the same kind:
- once any model call on the machine succeeds, a main session stuck on an API error gets Esc and "continue";
- a stuck background agent is stopped by its parent and started again;
- every action is logged.

Bob called a one-hour wait "way too long". On 12-02, calls through the proxy failed between 09:00 and 09:30. After
that, 48 seats on seven teams sat on `API error · retrying in 2h · attempt 1/300` for close to four hours, although
the API was answering again by 10:20.

Creator #23790 (2026-12-02, the mail watch) confirms that Bob's order also covers the other way a call fails: "a
session whose last turn ended on an API error gets the resume line once any model call on the machine succeeds"
(section 3).

Creator #23909 (d) and #23925 (2026-12-02, the mail watch), from moot #23886 and Orc-Moot #23924, add the helper that
goes quiet (section 4, points 4 to 6). The loop's patrol and `watch-agent` both called a quiet lead dead. On moot that
day, one lead had waited 10.8 hours on a foreground coder call whose test job never returned, and another was alive and
committing while `watch-agent` said `STALLED, no transcript write for 127 min`. A new lead was started in a folder that
still had a live one, three leads in one folder.

The loop's code is in `v2/codeteam2/`. Claude Code's unattended retry mode (`retry_watchdog`, on by default) stays
on. That mode is what holds a session in this wait. This file says how the loop ends the wait, and how it resumes a
session whose turn ended on an API error.

## 1. The retry line
1. **What it is.** While Claude Code waits to retry a refused call, the bottom of the session's pane shows a line
   that reads, in any case, `retrying in <time>` and `attempt <n>/<m>`. Claude Code 2.1.328 shows, for example,
   `API error · retrying in 2h · attempt 1/300`. During the wait:
   - herdr shows the session `working`;
   - the session's transcript ends on the `api-request` entry for that call, with nothing after it.
2. **How the loop finds it.** The loop reads the pane of each session herdr shows `working`. To keep reads few, it
   may read only the panes of sessions whose transcript ends on an `api-request` with nothing after it: a session in
   the wait is always in that state.
3. **An episode.** An episode begins when the loop first sees the line. It ends when a read shows the line gone, or
   the session absent. Once the loop has sent its Esc in the episode (§2.2), the line gone no longer ends it: it ends
   when the loop types the resume line, or the session is absent (§2.3).
   - A loop that starts and finds the line already there begins the episode at that sighting.
   - The countdown in the line changes as it runs, and that does not begin a new episode.
4. **Status.** For the whole episode, `codeteam2 status` shows the session's note `API ERROR: <the line>`, and the
   deck shows its `api error` flag.

## 2. Ending the wait
1. **When the loop acts.** It acts once both of these hold:
   - the line has stood 5 minutes from the start of the episode;
   - a seat of the same model family has finished a turn after the episode began.

   What those words mean:
   - **A seat** is any session that a codeteam loop runs on this machine, for any team.
   - **A finished turn** is one whose last answer came from the model. A turn that ended on an API error does not
     count.
   - **The family** is the model's name without its version, so `claude-opus-5-5` is `opus`. For the stuck session,
     it is the model named in its unanswered `api-request`. For the other seat, it is the model that wrote that
     seat's last answer, as its transcript shows.
   - **Machine-wide proof.** Each team's loop runs only its own sessions. So every loop writes to one record that
     all loops on the machine share: for each family, the time one of its seats last finished such a turn. Every
     loop reads that record for the second condition. The loop lane picks the file.
2. **The keys.** The loop sends Esc to interrupt the wait.
   - Every session here runs Claude Code in vim editor mode. There, an Esc while the input box shows `-- INSERT --`
     only switches the box to normal mode and interrupts nothing.
   - So the loop sends a second Esc when the box showed `-- INSERT --` before the first Esc and the line still
     stands after it.
   - It never sends a second Esc in any other case, because two Escs at an idle prompt open the rewind menu.
3. **Confirming the interrupt.** The interrupt has taken when a read shows the line gone and herdr no longer shows
   the session `working`. Only then does the loop type the resume line (point 4).
   - While the line still stands, the interrupt has not taken. The loop types nothing and sends the keys again after
     another 5 minutes.
   - A read that shows the line gone while herdr still shows the session `working` does not confirm it either. The
     loop types nothing and sends no more keys, since the session may be at work, and reads again at each pass. The
     episode stays open until the loop types the resume line or the session is absent (Orc-Codeteam-jj #24031, from
     loop #24028: ending the episode there left a session idle with no resume line when the interrupt took late).
4. **The resume line.** The loop types this one line: "codeteam: Claude Code was waiting out an API retry since
   <HH:MM> (<the line>); the API answers again, so codeteam interrupted the wait. Continue the work in progress where
   it stopped."
5. **Typing into the pane.**
   - The Esc is a key sent without mail. So it takes the strict identity check of SPEC-gortex-additions-2026-11-28
     item 3, the same check as the No to a permission question.
   - A session with no recorded identity gets no Esc. The loop leaves it in the wait, its status note stays, and
     the orchestrator is told (point 7).
   - The resume line is a message, and the loop types it the way it types every message.
6. **Not an ended turn.** A turn the loop interrupted here is not a turn that ended on an API error. Section 3 does
   not apply to it.
7. **The orchestrator.** Once per episode, when the line has stood 5 minutes, the loop leaves the team's
   orchestrator one NOTE for its next prompt, the same way it reports an ended turn. The NOTE gives:
   - the session, the line, and since when;
   - either that the loop has interrupted the wait, or that it is waiting for a seat of the same family to finish a
     turn.

   When the stuck session is the orchestrator, there is no NOTE about it.

## 3. A turn that ended on an API error
1. **What it is.** When a call fails and Claude Code does not wait to retry it, the turn ends. The session sits idle
   at its prompt with the error at the bottom of its pane.
2. **Where the check runs.** The loop's check for such a turn reads the pane when a working session's turn ends.
   Today the call to it sits inside the pane-close block (`v2/codeteam2/scheduler/runtime_tick.py:132-135`), where
   the session is absent, so it never runs when a turn ends. It moves to where the loop sees a turn end.
3. **A stall.** A stall begins when the check finds the error at a turn's end. It ends when the session finishes a
   turn (§2.1), or is absent.
4. **The report** keeps today's rule. The loop reports the stall once: in its log, with a herdr notice, and with one
   NOTE for the orchestrator's next prompt. When the session is the orchestrator, there is no NOTE about it. The
   session takes mail as usual all the while.
5. **The resume line.** The loop types this one line once a seat of the same family has finished a turn after the
   stall began: "codeteam: your last turn ended on an API error at <HH:MM> (<the error line>); the API answers again.
   Continue the work in progress where it stopped."
   - The family is the model named in the session's last `api-request`. Seat, finished turn, family and the
     machine-wide record mean what they mean in §2.1.
   - There is no Esc. The turn has ended, so the line is a message, and the loop types it the way it types every
     message.
6. **Once per stall.** The loop types the resume line once in a stall. If the resumed turn also ends on an API
   error, the stall goes on. The loop types nothing more, and leaves the orchestrator one NOTE that the resume did
   not take. Mail still reaches the session as usual, and a turn it finishes ends the stall.

## 4. Helper agents
1. **Where a helper's record is.** A helper agent is an agent that a session started. Its transcript is in the
   `subagents` folder beside the session's transcript, and a `.meta.json` file beside the transcript holds its
   description.
2. **When a helper in the retry wait is named.** The loop names a helper in the retry wait (point 4) when both of
   these hold:
   - its transcript ends on an `api-request` written more than 15 minutes ago, with nothing after it;
   - a seat of the same family (§2.1) has finished a turn after the loop first found the helper in that state.

   A helper whose transcript was last written before the session's current start is not in the retry wait: point 4
   counts it dead.
3. **The NOTE.** The loop sends the session one NOTE naming every helper of that session that point 2 names.
   - For each helper, the NOTE gives its id, its description, and since when.
   - A helper inside another helper is named together with the session's own helper that it runs under.
   - The session stops each of its own helpers that is named, or that holds a named one, and starts it again. Bob: "a
     stuck background agent is stopped by its parent and started again".
   - The NOTE is mail, so it reaches the session as every message does. The tick scans for hung helpers after its
     delivery actions; a NOTE produced by that scan enters a later tick's delivery snapshot.
   - The loop caches helper transcript scan results by file size and nanosecond modification time, rereading new or
     changed transcripts. It still reevaluates the age of a cached pending request on each scan.
   - A helper is named once. A helper named later goes in a NOTE of its own.
4. **A quiet helper: handed back, in the retry wait, blocked or dead.** A helper that writes nothing for a while is one
   of these, read from its records and its session's. Neither quiet nor a missing process proves anything:
   - a helper runs inside its session's own `claude` process, so it has no process of its own to look for;
   - a lead waiting on a job writes nothing while the build queue runs the job;
   - a helper in Claude Code's retry wait can sit quiet for hours and then go on by itself. On 12-02, codeteam-jj's
     lead wrote nothing for 3 hours 17 minutes after its last `api-request`, then resumed (Orc-Codeteam-jj #23941,
     from loop #23940).

   The states:
   - **Handed back:** its transcript holds its hand-back. That is Claude Code's hand-back call (`SubagentHandback`),
     or a last answer that ends its turn, when either:
     - nothing it started is still running: no helper of its own, and no command it left running in the
       background; or
     - Claude Code has closed it since (`"finished": true` in the `.meta.json` beside its transcript), whatever it
       left running. Its session has its answer. A command left in the background can end with no notification
       written, as an auto-backgrounded Bash does, and a helper of its own is judged by its own records (loop #24495,
       Orc-Codeteam-jj #24505).
   - **In the retry wait:** its last entry is an unanswered `api-request`, and every tool call before it has its
     result. It is alive: Claude Code is waiting out an API retry. The retry line shows only on a screen, and a helper
     has none. Points 2 and 3 cover it, and it is never called dead.
   - **Blocked:** it is alive and waiting. Its transcript ends on a tool call with no result yet, which is a command
     still running or a helper of its own that it called and waits on. Or it ended its turn while something it started
     is still running, a helper of its own or a command it left running in the background, and Claude Code has not
     closed it. It is named with what it waits on and since when:
     - for a command, the command, plus a build-queue job's ticket when the command or its output names one;
     - for a helper of its own, that helper, with that helper's state under this point.
     A blocked helper is never called dead, and no new helper is started for it, however long it waits.
   - **Dead:** it has not handed back, and one of these records shows it gone:
     - its transcript ends on Claude Code's interrupt entry, `[Request interrupted by user]`;
     - its session's transcript stops it (`TaskStop` naming its id);
     - Claude Code has closed it (`"finished": true` in the `.meta.json` beside its transcript) with no last answer
       that ends its turn;
     - the session that started it has been replaced since: the helper's transcript was last written before the
       session's current start, a startup or a resume recorded in the session's own transcript;
     - the session that started it has ended: the process that ran it is gone, so every helper inside it is gone too.
       Claude Code writes no record when a session ends, so this is read from the loop's own records, never from a
       transcript. They show the seat's pane closed, the seat absent from herdr, or the seat started since under
       another session id. A fresh start writes a new transcript, so the old one never shows a later start.
       The pane closed or the seat absent counts only when two reads at least 60 seconds apart both show it, each a
       read where herdr answered: its server is running and it lists at least one other seat of the team. A herdr
       restart reads as every seat absent, and a helper named dead then would get a second helper beside it in its
       folder (point 5; Kong, Orc-Codeteam-jj #24294).
   - **Quiet, in none of these states:** it is named with its last entry and since when. It is never called dead,
     however long it is quiet. Only a record of a helper's end shows it dead.

   No new helper is started in a folder whose helper is in the retry wait, blocked or quiet. It would overwrite the
   working copy of the helper still there (Orc-Codeteam-jj #23938: a second lead in one folder did). Point 3's restart
   stops the named helper first, and that stop makes it dead.
5. **Telling the session of a dead helper.** Within 5 minutes of finding a helper dead, the loop sends its session, as
   it runs now, one NOTE naming it.
   - The NOTE gives the helper's id, its description, its folder, the time of its last transcript entry, and what that
     entry was.
   - A dead helper inside another helper is named together with the session's own helper that it runs under, as in
     point 3.
   - The session starts a new helper for the work, in the same folder, from what that folder holds. Where the dead
     helper ran under one of the session's own helpers, the session stops that helper and starts it again.
   - No NOTE goes for a helper its session stopped itself. None goes for one that the session's first prompt after a
     restart already named (SPEC-branch-flow-v5.5 §9 step 9).
   - A helper is named dead once.
   - When a helper is found dead but its TaskStop source cannot be read, the loop holds the notice and records when it
     first found the stop unknown. If the source becomes readable first, the ordinary judgment applies. Otherwise,
     after 1800 seconds it names the helper once in the dead NOTE, marked `unknown-stop`, without the first-prompt
     exemption.
   - A helper in any other state gets no NOTE of its own. Point 6 names it where the patrol or `watch-agent` reports.
   - Each tick has a 16,000,000-byte transcript-read budget, reset at the start of the tick, with an allowance for
     one read beyond the budget. A deferred read is unknown, not evidence of death; its judgment continues on a
     later tick. A patrol round with a deferred read records no findings and is rerun, carrying forward eligible
     judgments and already-read transcript data.
6. **The patrol and `watch-agent` take the same rule.** Neither judges a helper by a quiet transcript, a quiet folder,
   or the processes in its folder.
   - The patrol's `DEAD LEAD` line names only a lead that point 4 finds dead. A lead in another state gets a line
     naming that state and since when instead: `BLOCKED LEAD` with what it waits on, or a lead in the retry wait or
     quiet, named as such.
   - A lead the patrol holds a row for, whose helper it finds among none of its coordinator's helpers as the
     coordinator runs now, gets a `LEAD NOT FOUND` line naming the row. A coordinator cleared since it started the
     lead runs under a new session id, and the patrol searches no earlier one (Orc-Codeteam-jj #24031, from loop
     #24028). The line never calls the lead dead: the patrol holds no record of its end (point 4).
   - **A row's lead** (loop #28819, Orc-Codeteam-jj #28821; ADR 0283). It is the helper of the coordinator's session
     that a row token names as `agent-<id>`, that the row's stage names as `lead <id>` at its start, or whose first
     prompt or any later one names the row's tree. A `SendMessage` resume counts as a later prompt. When several
     helpers match, the one written most recently is the lead.
   - **A stage-only row** has no `agent-` tree token, and its tree path does not exist (none given, or gone). Such
     a row gets a line only when its lead is found. With none found it gets no `LEAD NOT FOUND` line and ages as v1
     parks it, since the coordinator acts on a folder and the row has none (ADR 0059). One predicate decides it,
     `dan.policy.stage_only_row(trees, tree_exists)`, and the caller answers `tree_exists`.
   - A row whose stage starts with a wait word (`blocked`, `waits`, `waiting`, `held`, `handed` or `accepted`, in any
     case) gets no lead line, since it waits on purpose.
   - `watch-agent` exits 3 only for a helper that point 4 finds dead. For a helper in any other state it goes on
     waiting. Its exit 4 line names the state, what the helper waits on, and since when.

## 5. The log
Every sighting, key, resume line and NOTE goes to the loop's log, with the session and the time. Bob: "every action
is logged".

## 6. Done when
Loop's tests show:
- that a pane showing the retry line while herdr shows the session `working` begins an episode, and that status
  shows `API ERROR: <the line>` for it, as one episode however the countdown changes;
- that nothing is sent before the line has stood 5 minutes;
- that nothing is sent before a seat of the same family has finished a turn after the episode began, and that this
  includes a seat of another team, through the machine-wide record;
- that a seat of another family does not count, and neither does a turn that ended on an API error;
- that the loop then sends Esc;
- that it sends a second Esc only when the box showed `-- INSERT --` before the first and the line still stands,
  and never a second Esc otherwise;
- that the resume line is typed only once the interrupt is confirmed, and that while the line still stands the
  interrupt is tried again after another 5 minutes, with nothing typed;
- that a read showing the line gone while herdr still shows the session `working` keeps the episode open, with no
  key sent and nothing typed, until a later read confirms the interrupt or the session is absent;
- that a session that fails the identity check gets no Esc and keeps its status note;
- that the orchestrator gets one NOTE per episode, and none about itself;
- that a turn the loop interrupted is not reported as a turn that ended on an API error;
- that the check for a turn that ended on an API error runs when a working session's turn ends, and reports the
  stall once;
- that such a session gets the resume line, with no Esc, once a seat of the same family has finished a turn after
  the stall began, and nothing before;
- that the resume line is typed once in a stall: a resumed turn that ends on an API error again gets no second line,
  and the orchestrator gets one NOTE that the resume did not take;
- that a helper whose transcript ends on an `api-request` more than 15 minutes old is named in one NOTE to its
  session when a turn of the same family has finished since, together with the session's own helper it runs under;
- that a helper transcript last written before the session's current start is not named under point 2, and is
  named dead (point 4);
- that a helper is named once;
- that a helper whose transcript ends on a tool call with no result, or on a turn it ended while a helper or a
  background command it started still runs and that Claude Code has not closed, is named blocked with what it waits
  on, and is never named dead however long it is quiet;
- that a helper whose last answer ends its turn and that Claude Code has closed since is handed back, whatever
  command or helper of its own it left running, and is never named dead;
- that a helper is named dead only on one of point 4's records: the interrupt entry, its session's `TaskStop`, closed
  without a hand-back, or its session replaced or ended since it started;
- that a helper is named dead when the loop's records show its session ended: the seat's pane closed, the seat absent
  from herdr, or the seat started since under another session id, with no Claude Code record needed;
- that a pane closed or a seat absent counts only on two reads at least 60 seconds apart, each made while herdr's
  server runs and lists another seat of the team, so a herdr restart or a single read names no helper dead;
- that a dead helper is named in one NOTE to its session within 5 minutes, and that no NOTE goes for one its session
  stopped itself or named in its first prompt after a restart;
- that a helper in the retry wait, or quiet in none of point 4's states, is never named dead however long it is
  quiet;
- that a helper that has handed back, whether by `SubagentHandback` or by a last answer, is never named dead;
- that the patrol's `DEAD LEAD` line names only a dead lead, and that a blocked lead gets `BLOCKED LEAD` with what it
  waits on;
- that a lead whose row the patrol holds, and whose helper its coordinator's current session does not hold, gets
  `LEAD NOT FOUND` naming the row, with no search of earlier session ids, and is never named dead;
- that a stage-only row (no `agent-` tree token, its tree gone or never given) whose lead is not found gets no
  `LEAD NOT FOUND` line, and that a row whose stage starts `lead <id>` finds that helper;
- that each action is in the loop's log.

`watch-agent`'s tests show that it exits 3 only for a dead helper. A helper blocked, in the retry wait, or quiet gives
exit 4 naming its state, whatever processes its folder holds.

The loop's README rows for stuck agents and for rate limits say what this file says.

## 7. Not chosen
1. **Turning `retry_watchdog` off.** Claude Code would then end the turn on the error after its own short retries.
   The session would sit idle at the prompt with nothing to wake it, so one stall would replace another.
2. **A fixed backoff, or a cap on resumes per tick, as v1's typed resume had.** Every episode waits for fresh proof
   that the model answers. So if the outage comes back, it holds every stuck seat again without a backoff or a cap.
3. **Proof from any Claude Code transcript on the machine, Bob's own sessions included.** The seats of every
   codeteam team are proof enough, and a loop reads only the sessions it runs.
4. **Acting on the transcript alone.** A long answer can also leave a transcript ending on its `api-request` for
   minutes. Only the line on the screen shows the wait.
   - A helper has no screen. For that reason it waits 15 minutes rather than 5, so a helper in the middle of a long
     answer is rarely named.
5. **The loop stopping a named helper itself.** Bob's order gives that to the parent, which knows what the helper was
   doing.
6. **An Esc before the resume line after an ended turn.** There is nothing to interrupt, and an Esc at an idle
   prompt can open the rewind menu.
7. **A second resume line in the same stall.** An error the session's own call causes, such as a request too large,
   would come back after every resume line, and every turn another seat finished would set off the next one.
8. **Quiet time, an empty folder, or a missing process as proof that a helper is dead.** These were the patrol's 60
   minutes with its folder untouched and nothing running in it, and `watch-agent`'s 12 minutes with no build process.
   - A helper waiting on a build-queue job is quiet, and the job runs outside its folder.
   - A helper in the retry wait is quiet for as long as the wait lasts.
   - A helper has no process of its own to be missing.
   Starting a second helper beside a live one is the costly mistake, and it happened three times in one folder. That
   also rules out a quiet time after which an unknown state counts as dead.
9. **A limit on how long a helper may stay blocked.** What it waits on has its own limits, such as the build runner's
   hang backstop (SPEC-build-job-exit-2026-11-30). A job that never returns is that tool's fault to fix, and naming
   the wait is what lets the session see it.
10. **Holding a closed helper as running until its background work sends a notification.** A command left in the
   background can end with none written, so such a helper went from running to dead once Claude Code closed it. From
   loop's publish of 046e5653 on, the dead NOTE named helpers dead that had finished their work: three of runtime's,
   one of them under a live lead (runtime #24493, loop #24495). Acting on it restarts finished work or stops a live
   lead, the costly mistake point 8 names.
