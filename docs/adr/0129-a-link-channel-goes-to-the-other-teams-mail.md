# 0129: A link channel goes to the other team's mail

- **Date:** 2026-12-11
- **Who decided:** creator #30452, marked REQUIRED. Orc-Dan ordered it to loop (#30515, #30783) and to runtime
  (#30746). Kong's check of runtime's say-link-forward (runtime #31128) found the spec line stale, and Orc-Dan
  passed it on (#31130). The designer wrote the line, as built.
- **What changed in the spec:**
  - SPEC-mail-to-named-sessions §1.3 said "A link channel is unchanged". It now says that both `say` commands
    forward a `link:` message to the other team's mail, by these steps:
    - find the peer's manifest beside the sender's, then in the checkout's `teams/`;
    - send `link:<team>` to that team's orchestrator and `link:<assistant>` to that session, through the mail route
      when the team runs on another machine;
    - deliver nothing on the sender's side, and keep no mirror in the sender's general log;
    - refuse, naming the `codeteam2 say` command, when no manifest names the peer;
    - add the link log's line only after a forward succeeds.
  - The opening and §3's done-when line say the same.
- **Why:**
  - The link log was written, but nothing in v2 read it. Fourteen model hand-offs from aimodel to moot, sent that way
    from 12-09, never arrived, and creator relayed them by hand.
  - Loop built the forward in codeteam2 (squash 0acfb132, on main). Runtime made v1 `codeteam say link:` hand off to
    it (say-link-forward, joined 7af638dc).
- **The designer's call:** "reaches the other side only" stays, and now also means no mirror in the sender's general
  log. That matches what §1.3 and §1.5 already said. Loop's #31129 removes the mirror that `forward.py:24` writes
  today.
