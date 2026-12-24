# 0192: A harness per seat, and a fallback is a harness switch

- **Status:** accepted. The per-harness ADRs follow, Codex first, each checked against that harness's command-line
  tool. Orc-Dan orders the lanes from them (Orc-Dan #42047's split).
- **Date:** 2026-12-23
- **Who decided:** Bob, in his multi-harness work order of 2026-12-22 (creator #42044 and #42045). The work order's
  own file is missing on both machines, so these lines come from creator's mail record of it (creator #44216). The
  designer wrote the lines.

## What changed in the spec

SPEC v5.5 §31 gains steps 6 to 10:
6. Each seat names its harness, and a seat that names none runs on Claude Code. A model in a harness the rules do not
   allow it in is refused, with the rule as the reason.
7. A fallback is a harness switch. The seat keeps its model where the rules allow it. With no allowed harness left,
   the assignment stops, and nothing is substituted.
8. A helper on another vendor's model runs as a peer seat in its own harness, never as a subagent inside the caller.
9. Grok Build's skills and commands are approved, placed from the one source.
10. The order of teams: Codex-only, agy-only, Grok-only, the two-hour demo, cross-harness messaging, then aimodel. One
    ADR per harness covers the eleven items.

## Why

- **The rules come before the lanes.** Orc ordered no lane until the rules were written. §31 steps 1 to 5 held only
  aimodel's routing rules.
- **Fallback and routing agree.** Bob's "fallback is a harness switch" and Designer-Model's "no substitution" are one
  rule. The seat may move to another harness, but never to another model, and never to a harness its model may not
  run in.
- **Peer seats keep each harness whole.** Each harness enforces its own hooks, trust and quotas. A foreign model run
  inside another harness's subagent would escape them.
