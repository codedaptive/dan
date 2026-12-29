# 0295: Claude subagents under a Codex seat run through claude -p; agy and Grok drivers start now

- **Status:** accepted; Orc-Dan assigns the owners.
- **Date:** 2026-12-29
- **Who decided:** Bob, via creator #65767, for Dan 1.2 and Dan 2.x.

## What changed in the spec (SPEC v5.5 §31)

- **Step 8.** When Codex is a team's primary harness, every subagent on a Claude model runs as its own `claude -p` process, started through Dan's driver. Its brief is the process's input and its report is the output. A Claude model is never sent through Codex: not on a first start, a retry or a fallback. When `claude` cannot run, the assignment is reported unavailable and nothing takes its place.
- **Step 10.** The native agy and Grok Build drivers start now, beside Codex, through the existing driver interfaces. The first text ran them in sequence after a Codex-only team. A CLI that cannot run on the host is reported unavailable.

## Still owed

Each driver gets its §33-style section and ADR, covering step 10's eleven items, each checked by running that CLI on this Mac.

## Amendment 1 (2026-12-29): the routing row and the harness values

- **Who decided:** the designer, mirroring Dan 2.x ADR 2083 (Designer-Dan2x #65779, through Orc-Dan #65780).
- **What changed in §31:**
  - Step 2 adds the row "Claude models: Claude Code only, never Codex". The shared table's `other` row had allowed Codex for any model that is not OpenAI (lib/dan/model/harness/routes.py).
  - Step 2 names the harness values `claude_code`, `codex`, `agy` and `grok`. 1.x keeps `claude_code`, the install record's key and `Harness` in harness.py:5. Dan 2.x's `claude` names the same harness.
  - Step 10: an unavailable CLI names itself and its reason (missing, not executable, or failed to start), and never falls back silently.

## Amendment 2 (2026-12-29): Grok models on Grok Build only, and the four values

- **Who decided:** the designer, on Coord-shared #65812 (from #65778).
- **What changed:**
  - §31 step 2 adds "Grok models: Grok Build only". Grok had fallen under "any other model".
  - The four canonical values are `claude_code`, `codex`, `agy` and `grok`, and `claude` is only the binary's name.
  - §25 step 1's `[harness]` keys add `agy` and `grok`. ADR 0140's `grok_build` is not a key Dan reads.
