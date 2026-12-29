# 2083. Native agy and Grok seats; Claude helpers of Codex seats run as claude -p

- Date: 2026-12-29
- Decided by: Bob (creator #20000); written by Designer-Dan2x for Orc #20002
- Status: accepted

## What changed

- herdr-core §17.9: harness values `claude`, `codex`, `agy`, `grok`; `[agy]`/`[grok]` install tables; launch lines
  without any permission-bypass flag; walls, mail, resume, children, unavailability, owners.
- SPEC-model-routing rule 1: the Grok row (native `grok` harness, models from `[grok] models`); rule 4a (Claude
  children of a Codex seat run as `claude -p`); rule 4b (a native CLI that cannot run is reported, never replaced).

## Why

Bob directed native agy and Grok drivers alongside native Codex in both Dans, every Claude subagent under Codex
through `claude -p`, never a Claude model through Codex, and explicit unavailability over fallback. Rule 4 refused
every cross-harness child (`_check_child` in `lib/dan/model/route.py`), so 4a is a named exception.

## Amendment 1 (2026-12-29, Orc #20025)

§17.9 item 1 names the install-record keys: `[harness] agy`/`grok` and the `[agy]`/`[grok]` tables; ADR 0140's
`grok_build` is not read.

## Amendment 2 (2026-12-29, Orc #20042, Orc-Dan #20036)

§17.9 item 7's owners follow the walls: loop owns the 2.x launch line, script, Screen readers, resume and mail;
runtime the v1 side and init's install gate. §17.3: a typed Codex send waits for a visible, focused, empty composer.

## Amendment 3 (2026-12-29, Orc #20068, decision agy-grok-tool-names)

Option (b): no hook recognition rows for agy or grok, since neither CLI documents a hook interface; children are
routed by Dan's driver only; grok launches with `--no-subagents`; agy's `--remote-agent` is never used.

## Amendment 4 (2026-12-29, shared #20117, Orc #20119)

§17.9 item 2: one launch door. `check_launch` takes the harness, and agy and grok dispatch go through it, never
straight to `validate_launch` (house design rule 2).

## Amendment 5 (2026-12-29, shared #20125)

§17.3: a typed Codex send is `type_text` (no Enter), a clock-slept gap, then one Enter; the turn start comes from hc
status or events, not from a send's `started`.

## Amendment 6 (2026-12-29, shared #20137)

§17.9 item 1: the raw `[harness]` dict keeps passing every boolean through (the `claude_code` reader needs it); the
named fields are the only ones acted on, and `grok_build` is never one of them.

## Amendment 7 (2026-12-29, Designer-Dan #20147)

SPEC-model-routing rule 4c and §17.9 item 2: agy and grok always get an explicit model, and the model the CLI reports
after the first turn is checked; another family stops the assignment. Grok 2.0.31 with no model answered on a Claude
model, outside Claude Code. Same rule as 1.x's grok-reported-model-check.

## Amendment 8 (2026-12-29, Designer-Dan #20315)

Rule 4c: agy 1.6.5 reports only a selection echo; a matching echo passes as evidence kind `selection-echo`, a missing
or different one stops; the check moves to the answering model once agy reports it. Grok proven by `modelUsage`, which named the model `grok-4.7` in 1.x loop capture (Designer-Dan #20315); grok-4.7 is the model reported, not a CLI version.

## Amendment 9 (2026-12-29, Designer-Dan2x, Orc #20551, lwymnmyz#10)

§17.9 item 7 names loop as the owner of the `claude -p` child of a Codex seat, started through `check_launch`, built
after the Codex demo (the demo needs no Claude child). Grok's `--allow`/`--deny` wait for a capture proving grok
honours them; the shims and changed-paths check hold the walls meanwhile.

## Amendment 10 (2026-12-29, Designer-Dan2x, Orc #20555, Kong on otmpvpru)

§17.9 item 5 states that the hook passes every start on an agy or grok seat, Claude-named ones included; rules 2 and 4
hold there at `check_launch` and in the reported-model check. The rule 4 refusal cite now names `_check_child` in
`lib/dan/model/route.py`, not a line number.

## Amendment 11 (2026-12-29, Designer-Dan2x, Orc #20579, creator #20001)

Amendment 9's timing is corrected: the `claude -p` child is built alongside Codex, not after the demo; the demo does
not wait on it. Until it lands, a Codex seat starts no Claude child.

## Amendment 12 (2026-12-29, Designer-Dan2x, Orc #20610, loop preflight)

The trigger for the `claude -p` child: the Codex CLI starts children itself, and only hooks' `agent_effort_guard`
sees the start. The guard hands a Claude-model start under a Codex seat to loop's launcher and blocks the native
start with a message naming the child and its report file (or the refusal reason). Item 7 now says harness `claude`
(item 1's value); amendment 9's `claude_code` was the install switch name, not the harness value.

## Amendment 13 (2026-12-29, Designer-Dan2x, Coord-loop #20795)

§17.9 item 6: the native probe takes the caller's deadline (30 s by default). The `claude -p` launcher passes its
caller's deadline through, and the Codex hook passes 8 s, since the hook itself times out at 10 s and a 30 s probe
could never report inside it.

## Amendment 14 (2026-12-29, Designer-Dan2x, Orc #20958, loop zzxuzwvr#3)

§17.9 item 7 states the interface promises of loop's `compose_team` and `launch_claude_child`, as built in
`lib/dan/team/team_compose.py` and `team_claude_child.py`.
