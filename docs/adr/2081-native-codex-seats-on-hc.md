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

## Amendment 2 (2026-12-28, Coord-loop #18890, loop-codex-inventory.md)

§17.4 adds: an unknown screen holds mail on a Codex seat; transcript-reading features use `read_codex_turn` or are off
and named for Codex; stop and halt use Codex's own exit and interrupt; handoffs are written by the seat through the
verb, with hook equivalents through the map.

## Amendment 3 (2026-12-28, runtime #18962 via Orc-Dan2x #18968)

§17.6 writes out the trust steps instead of citing 1.x §33 step 11: init runs the approval, runtime copies only the
plugin's hook-trust tables and `[tui]` plus project trust, runtime hashes the highest installed plugin version's
`hooks/hooks.json`, and shared's writer records it per team under `[codex.hooks_sha256]` because `install.toml` is
host-wide. Hooks writes `.thread.json`; loop reads it.

## Amendment 4 (2026-12-28, Designer-Dan2x; Orc-Dan2x #19343, demo gap X7)

§17.2 names the install record's key for the Codex binary: `install.toml`'s `[codex]` table holds `path` and
`version`, beside `[codex.hooks_sha256]`. `[harness] codex` stays a boolean, and 1.2's `[harness.codex]` table is not
read. The spec said the binary came from the install record but named no key for it.

## Amendment 5 (2026-12-28, Designer-Dan2x; Orc-Dan2x #19353 Chose)

§17.6 item 1: init prints the approval run's command line and stops before the landing entries while the team's
`[codex.hooks_sha256]` is missing or stale; a person runs it and init's rerun copies the trust and records the hash.
Init does not open the session itself, which keeps the approval a person's act in their own terminal.

## Amendment 6 (2026-12-29, Designer-Dan2x; fix-forward uxzklxzo#4)

herdr-core §13 runtime's tools records the companion-tool hold as published in runtime c6d8c86e8: `codeteam-type-all` and `codeteam-continue` hold every Codex seat and never type into its approval or idle pane; an invalid `harness` value is isolated to its seat.

## Amendment 7 (2026-12-29, Designer-Dan2x; shared #19917, Orc #19906)

§17.6 item 2 defines the launch folders (runtime's `launch_dirs`: team root, orc repo, assistant and lane working
folders) and drops the dangling "§15.10 F4" citation for the trial-trust-team-root decision. The seat config check
admits `[projects]` keys for exactly that set.

## Amendment 8 (2026-12-29, Designer-Dan2x; Coord-loop #19997, Orc #19992)

§17 mail: a typed send to a Codex seat waits for hc at input and a known Codex screen, reads nothing back, and on no
turn holds the seat with one fault line, never retyping. From 1.2.x pilot 2cabde247, where typed text lost its first
characters and Enter did not submit.

## Amendment 9 (2026-12-29, Kong #20200, Orc #20203)

§17.2 and §17.6 name the team's `CODEX_HOME`: `<team folder>/codex-home`. Init wrote `team/codex` while the launch and
readers used `team/codex-home`, so every Codex launch after init refused with profile-missing.

## Amendment 10 (2026-12-29, finding qttrkyuq#5, Orc #20237)

Runtime's tools: harness per seat (seat, else team, else `claude`), §17.2 per seat; the v1 launch side refuses or
skips Codex seats by name and never starts them on Claude.

## Amendment 11 (2026-12-29, Coord-loop #20370, Kong on ff-codex-start-record)

§17.2 names the three folders: `-C` is the launch folder (a lane seat's worktree); `.thread.json` and the session
directory are in the seat home; `CODEX_HOME` is the team's `codex-home`, not per seat.
