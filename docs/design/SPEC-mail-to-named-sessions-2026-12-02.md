# Mail reaches the sessions named in TO, on every channel of the team (2026-12-02)

**Source.** Creator #23789 (2026-12-02, the mail watch acting for creator while Bob is away; required, throughput).
Coordinators posted `READY Kong` on their lane's channel. The message reached the coordinator's own inbox and the
orchestrator's, but never Kong's, although the record reads `READY Kong`. Finished squashes sat unreviewed, and
nobody was told:
- jin #4526 (procio, 3 h 25 min);
- htao #2817 (cli, 1 h 15 min);
- tao #5117 (rules, 2 h 8 min), addressed to `kong`;
- htao #2540 and #2570 on 12-01.

Each shows `"chan": "lane:<zone>"` in the orchestrator's inbox file and no row for Kong in `messages.db`.

There are two `say` commands:
- **`codeteam say`** (`bin/land_v55/session/say/`) posts the line to the channel's log and drops a copy in the inbox
  of each session the message concerns. This file is about that command.
- **`codeteam2 say`** (`v2/codeteam2/cli/cmd_say.py`) already reaches the session named in TO on any channel, and it
  matches a session's display name without regard to case. Nothing here changes it, except a link channel (§1.3),
  which both commands deliver the same way.

## 1. Who a message reaches
1. **The sessions named in TO.** On each of the team's own channels (general, a lane's channel and an assistant's
   channel), a message reaches every session named in TO.
2. **The channel's own readers,** as today. Each channel also reaches:
   - **general:** the orchestrator. For TO `all`, it reaches every staff session and every assistant.
   - **a lane's channel:** that lane's coordinator and the orchestrator.
   - **an assistant's channel:** that assistant and the orchestrator.
3. **A link channel goes to the other team's mail, and to nothing on this side** (2026-12-11, ADR 0129; creator
   #30452). This holds for both `say` commands. `codeteam say link:<name>` hands the message to `codeteam2 say`'s
   link path.
   - **The other team.** The other team is found from its manifest: first the manifests beside the sender's, then
     the checkout's `teams/` folder, never the sender's own. For a named recipient, `codeteam2 say` also matches
     a peer's orchestrator seat name case-insensitively when it differs from the default or is explicitly set in
     the peer's manifest, including an explicit `Orchestrator`. An implicit default alone is not a match.
   - **Delivery.**
     - `link:<team>` reaches that team's orchestrator, as `codeteam2 say <its manifest> general <from> <TYPE> orc
       <text>` would.
     - `link:<assistant>` reaches that session in its own team the same way. This covers an assistant's own links.
     - Both go through the mail route when the other team runs on another machine.
       - **Only a tool under the home is queued** (shared xvvklnup#261; ADR 0239). The other machine runs the queued
         program from its own home, so the program must be an absolute path under the sender's home. Any other
         program is refused with `mail for <machine> not queued: program <program> is not a path under <home>`, and
         nothing is queued.
     - **A manifest on another machine** (FIX-FORWARD yvvvxmuq#11; ADR 0237). A manifest link beside the sender's,
       or in `teams/`, may point at a file that is not on this machine, so the link dangles here.
       - It is still found, by its target's file name: `team-<team>/…/<team>.toml` names the team.
       - The same holds for a TO on general that names that team's orchestrator.
       - The message is queued only when the mail route names another machine for that team.
       - When the route names this machine, or the target's name is not the linked team's, the command refuses as
         below and sends nothing.
     - **No hand-off state** (FIX-FORWARD yvvvxmuq#9; ADR 0237). The sender's store has no state of its own for a
       message handed to the outbox. When the other side's `say` queued the message for another machine, the record
       reads `delivered` with the note `queued for <machine>`, and the sender's printed line says so too. Delivery from
       the outbox is the forwarder's work on that machine. A forward that failed or timed out stays `queued`, and the
       loop retries it (SPEC v5.5 §28 step 3). An outbox entry without a string `program` or an `args` list cannot
       run: the forwarder moves it to `refused/`, sends one NOTE to creator and makes no ssh call, before checking
       whether that machine is blocked by earlier mail.
   - **Nothing on this side.** The message reaches no session of the sender's team, and the sender's general log
     does not mirror it.
   - **Refusal.** When no manifest names the other side, the command sends nothing. It refuses, and names the
     `codeteam2 say` command that would reach that team.
   - **The record.** After a successful forward, the link's own log (`team-links/<a>--<b>.log`) gets the line, with
     TO as written. A failed forward writes no link line. It is a tool fault (SPEC v5.5 §28): its row stays queued for
     the retry, one fault line is written, and the command exits 0, since a caller never treats a tool fault as a stop
     (Coord-loop #51327, Kong; ADR 0255).
4. **Never the sender.** A message never reaches the session that sent it, even when TO names it.
5. **The record.** The channel's log keeps the line as today, with TO as written.

## 2. Matching a name
A name in TO matches a session without regard to case. The names are:
- the orchestrator's: `orc` or its name;
- a lane's: its name, or `Coord-<lane>`;
- an assistant's: its name.

So `kong`, `Kong` and `KONG` all reach Kong, and `coord-procio` reaches procio's coordinator.

## 3. Done when
The say package's tests show:
- that a message on a lane's channel with TO `Kong` reaches Kong's inbox as well as the coordinator's and the
  orchestrator's, and does not reach the sender's;
- that a message on an assistant's channel reaches the session named in TO as well as that assistant and the
  orchestrator;
- that a name in another case (`kong`, `coord-<lane>`, the orchestrator's name in lower case) reaches its session, on
  general and on a lane's channel;
- that TO `all` on general still reaches every staff session and assistant;
- that a message on a link channel reaches the other team's mail, and no session or general log on the sender's side
  (§1.3);
- that a TO naming the sender does not reach the sender.

## 4. Not chosen
1. **Refusing a TO name that matches no session.** On general and on a lane's or assistant's channel, a message that the
   orchestrator did not send always reaches the orchestrator. So a name that matches nobody still leaves the message
   with someone who reads it. Case
   was the one way a correct name went astray in the cases above. `codeteam2 say` keeps its own refusal of a name
   that would reach no one.
2. **Moving coordinators to `codeteam2 say`.** Which command a role file names is process. This file fixes the
   command the coordinators already use.
