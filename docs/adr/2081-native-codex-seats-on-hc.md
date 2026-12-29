# 2081. Native Codex seats on hc

- Date: 2026-12-28
- Decided by: Bob (native Codex as a primary harness and a replacement prerequisite, via creator #18852); the
  designer wrote the contract.

## What changed in the spec

herdr-core gains §17: Codex seats selected by `harness = "codex"` per seat or team; §33's launch, profile and policy
carried onto the 2.x launch script; `validate_launch` accepts `-p` only for the checked snapshot; mail by
`codex queue --thread` with pane typing as a logged fallback; resume from the thread record; `read_codex_turn` at
every transcript read; hooks through codex-map.json; trust approved by init; a first request/reply demonstration,
then §16.7's trial on a Codex-only team.

## Designer's calls

- **Effort:** the seat profile allowlist admits `model_reasoning_effort`, closing the gap Dan 1.2.x's mapping found
  (effort had no allowed key). Proposed to Designer-Dan for 1.x too.
- **`-p` in `validate_launch`:** 2.x refused every Codex `-p`; §33 depends on a checked profile, so the refusal
  narrows to unchecked profiles.

## Why

Bob requires native Codex before 2.x replaces 1.x. 1.x has the contract and part of the code; reusing it is the
shortest route, and 2.x's mail, holds and hc status are already harness-blind.

## Amendment 1 (2026-12-28, Dan 1.2 pilot findings: Designer-Dan #18854, Orc-Dan #18858; Director #18860)

§17.2: the host policy matches the team config's shape and is compared key for key; the allowlist admits the
marketplace table and `features`/`agents`; a refused launch never falls back to Claude. §17.3: a Codex seat's first
prompt carries no mail, which waits for `.thread.json` (this replaces the first text, which sent first-prompt mail as
for Claude). §17.8 separates what is verified from the pilot's findings and states how hooks, paths and approvals stay
enforced.
