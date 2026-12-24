# 0245: The Codex turn reader is a promised interface

- **Status:** accepted. Built on zone/shared at 27eaa860a (codex-rollout-reader).
- **Date:** 2026-12-24
- **Who decided:** the designer, writing the spec to the code on Coord-shared #50328, after Kong's check found no
  SPEC promise for the new public reader (Orc-Dan #50053, tptsnkur#108).

## What changed in the spec

SPEC v5.5 §33 step 10 gains two bullets:
- cost (`read_codex_rollout`) takes token usage from `token_count` events only;
- `dan.transcripts.read_codex_turn` returns `CodexTurn(context_tokens, reply, tool_calls)` from a rollout:
  - the context window from the newest `token_count`'s `last_token_usage.total_tokens`;
  - the last non-blank assistant reply since the newest user message;
  - the function and custom tool calls since that message, as `CodexToolCall(name, input, text)`.

## Why

- **Hooks repoints on it.** mode_context's 70 percent check and mode_stop need the current window and the last reply
  for a Codex seat (Coord-hooks #50046). A public reader that another zone calls needs a written promise first, so
  the caller builds to the spec, not to the code.
- **The window, not the total.** The old reader gave only cumulative tokens. A context check on a running total would
  fire too early and keep firing.
- **Since the newest user message.** That is the turn the stop and context checks judge, so an older turn's reply or
  tool calls never count for it.
