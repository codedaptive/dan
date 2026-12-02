# 0037: Rapid reload after every publish, and a deadline on restarts

- **Date:** 2026-12-01
- **Who decided:** Bob, 2026-12-01, through creator #22623 (B), marked required. Written into the spec by
  Designer-CodeteamJJ.
- **What changed in the spec:**
  - SPEC v5.5 §9 has a new step 9, "Rapid reload", which runs after every publish, a hotfix's included.
    - Scripts need nothing.
    - A seat whose role text, rules or skills changed is sent `re-read your role: <files>`.
    - A seat whose agent types, settings, MCP or environment changed is marked for restart.
  - A marked seat starts no new lead. It is restarted, resuming its conversation, once its leads have handed back.
  - If that has not happened within an hour, the loop restarts it at the end of its current turn. Its leads start
    again in their own folders.
  - §9's "Who" line names the loop for these restarts.
- **Why:** on 12-01, five of codeteam-jj's seats had shown `restart pending` since 11-30, in sessions started 11-20
  and 11-21. A restart mark waited for an idle moment with no mail and no background work, and a busy seat never had
  one. Creator's #22623, for Bob: "that must not happen again".
- **The designer's calls, where #22623 is silent:**
  - Which seats are told is decided by comparing the files each seat reads before and after the publish, after the
    roles are rendered again. Which source paths changed is not the test.
  - Queued mail does not hold a restart. The conversation resumes, and the mail is delivered after.
  - The hour applies to every restart mark, one from `codeteam2 restart-when-safe` included. That command still
    starts its session fresh. A mark already standing gets its hour from the loop's first run with this code.
  - A lead start is refused while the mark stands, rather than left to the seat to remember.
- **What it replaces:** nothing in the spec. Until now the loop's restart mark (`restart_pending`) had no spec and no
  deadline.

## Later the same day

Orc-Codeteam-jj (#22636) asked what counts in each group, and how a lead restarts. The designer wrote it into §9
step 9.
- **Re-read group:**
  - role text is the seat's rendered `roles/<seat>.md`;
  - rules and skills are what its `.claude` resolves to under `rules/` and `skills/`.
- **Restart group:**
  - agent definitions are what its `.claude` resolves to under `agents/`;
  - settings are its `.claude/settings.json`;
  - MCP is the MCP file it starts with;
  - its environment is the manifest's `[env]` and what the launch script sets.
- **How files are compared:** by content, before and after.
- **How leads restart:** after a forced restart, each lead that had not handed back is started new, from its work
  order, in the folder its predecessor left. Its brief points to that folder's work and the order's plan memory. A
  subagent's conversation is not resumed. A new lead from the order needs nothing beyond an ordinary lead start, and
  the folder and the plan carry the work.
