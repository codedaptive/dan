# 0063: The agent check's resumes go one at a time across the machine

- **Date:** 2026-12-02
- **Who decided:** Designer-CodeteamJJ, on Orc-Codeteam-jj #24174, from loop #24173, which worked from the
  transcripts creator #24149 gathered. Loop proposed this rule. Loop's own first pick was the cheaper per-team rule,
  and Orc picked the machine-wide one.
- **What changed in the spec:** SPEC-agent-check §1.3 gets one point. The check stops one seat for its resume at a
  time, across every team's loop on this machine. It stops the next seat only once the seat stopped before it has had
  its check after the resume, or 60 seconds after that stop, whichever comes first. The loops share one record for
  this, as they do for SPEC-api-retry-wait §2.1's finished turns. A seat waiting its turn keeps working. §3 gets the
  test row and §4 the route not chosen.
- **Why:**
  - Claude Code drops agents from a start that takes longer than about 4 seconds, and a burst of starts makes each
    one slower. `v2/codeteam2/start_held.py:4-6` records this, and it is why a team's starts are already staggered.
    That stagger is per team, though, and it lasts only until a seat's first turn. The check then stopped every due
    seat at once.
  - At 19:45 on 12-02, about twenty seats on several teams were stopped and resumed together, and resumed seats lost
    agents. This is likely the burst, but it is not proven.
  - Section 2.2 already spares the seats that can start a lead. So the seats that wait their turn are seats that
    cannot start one anyway, and they keep working meanwhile. Twenty minutes for the last of twenty costs less than
    a resume that loses agents.
- **Not chosen:**
  - **One resume at a time per team.** It needs no shared record. But every team's loop could still stop a seat at
    the same moment, and the 19:45 burst crossed teams.
  - **No order,** as before this change.
