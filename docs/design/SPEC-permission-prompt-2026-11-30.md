# A permission question in a session's pane (2026-11-30)

**Source.** Bob, approved and required, through creator #21535 (2026-11-30 08:23). Moot's Coord-tooling sat 11 h at
such a question, and it recurs. The agents' own rule, how to write a command that does not stop at one, is in every
team's codeteam-shared skill.

The loop's code is in `v2/codeteam2/`.

## 1. What the loop does
1. **What it looks for.** A permission question is Claude Code asking in a session's pane whether to run a command:
   "Do you want to proceed?". One example is "Dangerous rm operation not ruled out" on a subagent's Bash call.
2. **Status.** The loop's status shows such a session as `permission prompt`, never as `TYPING (mail held)`.
   - The deck shows it in two forms, as it shows `blocked`. Its focus box reads `permission prompt <duration>`. The
     row badge in its team box is too narrow for that, so it reads `prompt <duration>`.
   - The duration counts from when the loop first saw the question. Its Nos and their retries (point 3) do not
     restart it, so status shows how long the session has really stood there. Only a read that shows no question
     ends it, or the session going absent: it then shows no question, and once started again it begins a new
     sighting. A read that cannot see the pane shows neither, so the sighting and its duration go on through it
     (Coord-loop #51318, Kong; ADR 0254).
3. **The answer.** Once the question has stood 2 minutes from when the loop first saw it, the loop answers No: the
   choice labelled No, whatever its number. That is option 2 when the question offers Yes and No. Claude Code 2.1.328
   can also offer 1 Yes, 2 "Yes, and don't ask again", 3 No, and there it is option 3. The loop never answers Yes, in
   either form. No makes the agent's command fail, and the agent redoes the step safely. Yes could run an `rm` nobody
   checked.
   - **A read that cannot see the pane.** The 2 minutes before a No start again at the next read that shows the
     question, so the loop types a No only into a question it has seen stand for 2 minutes. The sighting's duration
     is not reset (point 2). A No sent up to 2 minutes later costs nothing, while a No typed into a pane the loop could
     not see might answer something else (Coord-loop #51318, Kong; ADR 0254).
   - **A No the loop cannot confirm.** The lines in points 4 and 5 go only once the loop has seen its No take: the
     question gone, or the cursor on the No row, which it then confirms with Enter. When it cannot see that, it sends no line and tries the No again
     after another 2 minutes, for as long as the question stands. Status shows `permission prompt` all that time.
   - **A question still shown after a confirmed No.** The agent may have asked again, and the loop cannot tell that
     from the question it answered. So a question still shown 2 minutes after a confirmed No is answered No again,
     as point 3 answers any question that has stood 2 minutes. The lines in points 4 and 5 go again once that No
     takes.
4. **The line to the session.** After the No, the loop sends the session this one line: "codeteam refused a command
   that stopped at a permission prompt; write the steps into a script file and run it, no rm inside bash -c,
   heredocs, make -f - or quoted traps".
5. **The line to the orchestrator.** The loop tells the team's orchestrator, in one line, which session it answered
   and which command the question showed.
6. **Typing into the pane.** The loop types the No and the line into the pane the same way it types every other key
   and message. So the identity check in SPEC-gortex-additions-2026-11-28 item 3 covers them, as it covers the rest.
   - A session started before that check, with no recorded identity (that item's point 7), fails it for the No, so
     the loop never answers its question. It waits for a person, the loop's blocked alert still goes out, and status
     still shows `permission prompt`. This lasts until the session's next start.

## 2. Done when
Loop's tests show:
- that a pane showing a permission question is detected, and its status reads `permission prompt`;
- that the duration shown counts from the first sighting, through a retried No;
- that the No is sent only after 2 minutes, and that Yes is never sent;
- that a No the loop cannot confirm is tried again every 2 minutes, with no line sent, while status shows
  `permission prompt`, until it takes;
- that a question still shown 2 minutes after a confirmed No is answered No again;
- that the session gets the line in point 4, and the orchestrator gets a line naming the session and the command.
