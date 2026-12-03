# The loop's agent check after a start (2026-12-02)

**Source.** Creator #24041 (2026-12-02 20:30, the mail watch acting for creator while Bob is away; required,
throughput), through Orc-Codeteam-jj #24043, answered by the designer in #24055.

The agent check was built before it had a spec. `v2/README.md`'s `resume` row describes it, and the code is
`v2/codeteam2/check_agents.py`. Claude Code can start a session without some of the agents its role allows, and the
check gives such a start one resume. From 15:00 on 12-02 it stopped and resumed about 20 seats on 8 teams. After each
resume it logged `its transcript listed no agents 120s after its start; not checked`, because a resumed session writes
no first listing. It writes only change lines, and none when its list is unchanged. Several resumes took types away:
tao Coord-procio went from 10 types to 5 and lost `request-lead` and `preflight-checker`, so it could start no lead.
Why a start gets a short list is not known.

## 1. The check
1. **When.** After a start's first turn, once the session is ready, not held, and past any hold for its background
   work.
2. **What it compares.** The types the session's transcript lists with those its agent file allows that have an agent
   file beside it. A type allowed but not listed is missing.
3. **The resume.** A start missing a type is stopped and started again once, as a resume of its conversation, except
   as point 2.2 says. The resume waits while background work runs in the session.
   - **One at a time across the machine.** The check stops one seat for its resume at a time, across every team's
     loop on this machine. It stops the next seat only once the seat stopped before it has had its check after the
     resume, or 60 seconds after that stop, whichever comes first. Every loop reads and writes one record that all
     loops on the machine share, as for the finished turns in SPEC-api-retry-wait §2.1. A seat waiting its turn keeps
     working as it is.
   - **Why.** Claude Code drops agents from a start that takes longer than about 4 seconds, and a burst of starts
     makes each one slower (`v2/codeteam2/start_held.py:4-6`). Each team's stagger covers only its own starts. At
     19:45 on 12-02 the check stopped and resumed about twenty seats on several teams together, and resumed seats
     lost agents (loop #24173, from creator #24149). The link to the burst is likely but not proven. The cost
     accepted: with twenty seats due at once, the last waits about 20 minutes.
4. **No listing.** A first start whose transcript lists no types within 120 seconds is logged and left unchecked.

## 2. After a resume, and which seats are resumed
1. **The list after a resume.** A resumed session's list is the list its transcript last showed, changed by each
   `agent_listing_delta` line written since the resume: the types in `addedTypes` join it, and those in
   `removedTypes` leave it. With no such line, the list is unchanged. The loop logs the list the seat has after the
   resume.
2. **A seat that can start a lead is never resumed.** The check never stops and resumes a seat whose list already has
   `request-lead`, whatever other type it lacks, `preflight-checker` included: a resume can lose it. The loop logs the
   types it lacks, leaves it as it is, and reports it (point 3). Between 02:37 and 04:28 on 12-03 the check resumed
   21 seats on 8 teams, and 8 of the 18 coordinators among them had `request-lead` before the stop and lacked it
   after (creator #24439 (1), Orc-Codeteam-jj #24441).
3. **Telling the orchestrator.** A seat that still lacks a type when the check is done with its start is reported
   once per start: after its one resume, when its resume was not made because background work runs in it, or when
   point 2 leaves it unresumed. The team's orchestrator gets one NOTE naming the seat and the types it lacks, and Bob
   one notice. There is no NOTE about the orchestrator itself. So a seat that cannot start a lead, lacking
   `request-lead`, is always reported once.

## 3. Done when
Loop's tests show:
- that after a resume the list is worked out from the `agent_listing_delta` lines, both added and removed, and that
  a resume with no such line keeps the list unchanged and is checked, not logged as listing no agents;
- that the list a seat has after a resume is in the loop's log;
- that a seat whose list has `request-lead` is never stopped and resumed, whatever else it lacks, `preflight-checker`
  included;
- that a seat still lacking a type after its resume, `request-lead` included, whose resume was not made, or that
  point 2.2 leaves unresumed, gives one NOTE to the orchestrator naming the types it lacks, once per start, and none
  when it is the orchestrator;
- that the check stops one seat at a time across the machine, through the shared record: a seat due in another
  team's loop is not stopped until the seat stopped before it has had its check, or 60 seconds have passed since
  that stop.

The loop's README row for `resume` says what this file says.

## 4. Not chosen
1. **A resume for any missing type.** That was the check before this file. A resume draws the list again and can
   lose the types a seat needs to start a lead.
2. **Sparing only a seat that has both `request-lead` and `preflight-checker`.** That was this file's first rule. It
   still resumes a seat that has `request-lead` and lacks `preflight-checker`, and a resume can take `request-lead`
   away (point 2.2), leaving a seat that cannot start a lead at all. Kept, `request-lead` lets it start one (creator
   #24439 (1)).
3. **Leaving a seat that point 2.2 spares unreported.** The first rule did so, for a seat that had both types. A seat
   spared now can lack `preflight-checker` or a coder, and the orchestrator is the one to act on that
   (Orc-Codeteam-jj #24441).
4. **One resume at a time per team.** It is cheaper, since it needs no shared record. But every team's loop could
   still stop a seat at the same moment, and the burst at 19:45 crossed teams.
5. **A fresh start of an idle seat after a resume that did not bring its types back** (creator #24680 (2) and (3),
   through Orc-Codeteam-jj #24695). Fresh starts come back short too, so the report (point 2.3) stays the check's
   last step. When a seat is wanted with a fresh start, it is asked for as before (jin #24434).
   - **Two short.** ccvcslib's Coord-lib, started fresh at 04:31 on 12-03, listed the same five types again (creator
     #24439). tessera's Kong, started fresh at 06:25, listed one type, `spec-guard-check` (creator #24680 (3)).
   - **One whole.** jin's Coord-checks came back whole from its fresh start at 00:37 (jin #24434).
   - **The cost.** A fresh start ends the seat's conversation, and it is itself a start the check would look at
     again.
