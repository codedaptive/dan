# 2011: the resolved model is checked against its harness after every override

- **Status:** accepted, not built
- **Date:** 2026-12-23
- **Who decided:** creator, carrying Designer-Model's staged AImodel routing rules (creator #2541, Orc-Dan2x #2543).
  The designer wrote the design.

## What changed in the spec
- **New: SPEC-model-routing-2026-12-23.md.**
  - One family table: OpenAI GPT runs in Claude Code and Codex, Neon and Helium only in agy, Claude in Claude Code,
    Grok in Grok Build.
  - Dan checks the model left after every override: implicit defaults, agent files, subagents, `/model`, retry and
    fallback.
  - A launch has one explicit model, and a child stays in its parent's harness.
  - An agy-only assignment stops rather than falling back.
  - A team may narrow the table, and AImodel does.

## Why
Each vendor's models run in that vendor's own harness, to keep inside each vendor's terms (multi-harness work order,
"Why"). A check of only the manifest's model misses the overrides that really pick the model. For an agy-only role, a
fallback would run the work on a model or harness the team excluded, so stopping is the safe failure.

## What a user sees
- A seat, subagent, retry or fallback on a model its harness doesn't allow is refused. The refusal names the source
  that set the model.
- A `/model` switch to a disallowed model stops the seat.
- An agy role whose agy is missing stops, and the orchestrator is told.

## Amendment 1 (2026-12-24): bake-offs are routed, and `fable` is a Claude alias

- **Who decided:** the designer, on hooks #3158 (designer's answer at 16:46, 2026-12-23). Recorded here on Kong's
  sev 3 on shared's model-family-fable (Orc-Dan2x #4690).
- **What changed in the spec (SPEC-model-routing §1 rule 1 and §2, e46959a6a):**
  - The Claude row's aliases are `opus`, `sonnet`, `haiku` and `fable`, each with optional `[1m]`.
  - A `bakeoff-worker` keeps the model it is given, but that model is routed like any other. One the harness doesn't
    allow, or the team's list leaves out, refuses the start. This replaces the zone spec's line that a bake-off is
    never refused for its model.
- **Why:** Claude Code's `Agent` tool accepts `fable` beside the other three, so refusing it would refuse a model
  the harness runs. A bake-off compares models, so it keeps its own, but it is still bound by the vendor rule above.
  A bake-off is how a disallowed model would most easily slip through.
- **What a user sees:** a subagent named `fable` starts in Claude Code. A bake-off on a model its harness doesn't
  allow is refused, naming the model and its source.
