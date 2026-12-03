# 0061: The agent check reads a resume's change lines, and never resumes a seat that can start a lead

- **Date:** 2026-12-02
- **Who decided:** creator asked for (a) to (c) in #24041. Orc-Codeteam-jj brought them in #24043, and
  Designer-CodeteamJJ confirmed them as spec lines in #24055. Loop builds them.
- **What changed in the spec:** a new spec, SPEC-agent-check-2026-12-02. It first states the check as it already
  ran: one resume for a start missing a type its role allows; a report when a resume fails or is not made; no check
  when a start lists nothing within 120 seconds. Before this change only `v2/README.md`'s `resume` row described it.
  Then it adds:
  - (a) after a resume, the seat's list is the list its transcript last showed, changed by each
    `agent_listing_delta` line: `addedTypes` join it and `removedTypes` leave it. No such line means the list is
    unchanged. The loop logs the list the seat has.
  - (b) the check never stops and resumes a seat whose list already has both `request-lead` and
    `preflight-checker`.
  - (c) a seat still lacking a type after its one resume, including one that cannot start a lead, is reported to the
    team's orchestrator once per start, naming the types it lacks. That report already existed. (a) is what lets it
    fire after a resume, and (b) keeps it from reaching a seat that can start a lead.
- **Why:**
  - **The check could not see a resume's result.** A resumed session writes no first listing, only change lines, and
    nothing when its list is the same. From 15:00 on 12-02, about 20 seats on 8 teams were stopped and resumed, and
    each was then logged "its transcript listed no agents 120s after its start; not checked".
  - **A resume draws the list again, and can lose types.** tao Coord-procio went from 10 types to 5 and lost
    `request-lead` and `preflight-checker`, so it could start no lead. tao Coord-rules went from 9 to 5, and tessera
    Coord-extract from 8 to 5. A seat that can already start a lead has more to lose from a resume than to gain.
- **Not chosen:**
  - **A resume for any missing type,** the rule before this change.
  - **Reporting a seat that has `request-lead` and `preflight-checker` but lacks other types.** It is not resumed,
    so it is not reported. It can do its work, and the log records what it lacks.
- **Open:** why a start gets a short list. It is worse at high load (creator #24041). Nobody has decided it.
