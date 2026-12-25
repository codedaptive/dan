# 0190: Which harness may run which model

- **Status:** accepted. Orc-Dan orders one resolver in shared and its callers in runtime, hooks and loop, each with a
  coverage check against aimodel's staged policy. Nothing is activated and nothing restarts.
- **Date:** 2026-12-23
- **Who decided:** Bob, through Designer-Model, relayed by creator #44145 (aimodel's routing rules). Bob on
  2026-12-22 via creator #42055: Claude Code stays the default path. The designer wrote the lines and chose one
  resolver, answering Orc-Dan #44146.

## What changed in the spec

SPEC v5.5 gains §31, "Which harness may run which model":
1. The model and harness an assignment runs on are resolved once, from every setting and override. That covers a
   blanket subagent override, an implicit docs model, `/model`, a retry and a fallback. The rules are checked on that
   final selection.
2. OpenAI models run in Claude Code, and in Codex once Dan drives it. Neon and Helium run only in agy, and delegate
   only to each other inside agy. Other models run where the team allows, with Claude Code as the default. The rules
   are data in shared, and a manifest may narrow them but never widen them.
3. A selection that breaks a rule, or needs a harness that is unavailable, does not start. One fault line and a NOTE
   go out, and nothing is substituted.
4. One resolver in shared is called at every point that starts or changes a model: runtime's role rendering, hooks'
   agent-effort guard, loop's launch, and a switch inside a session where the harness reports it.
5. Each lane's preflight reports the points its code does not cover.

## Why

- **Checked too early, a rule is bypassed.** A rule checked on the seat's own setting misses a blanket
  `CLAUDE_CODE_SUBAGENT_MODEL`, the docs seat's implicit model, a retry or a fallback. Each of those can put a model
  on a harness it must not run on. Only the final selection is the one that runs.
- **One resolver, not one per caller** (house design rule 1). Three lanes choose models today. Three copies of the
  rules would drift, and the first drift is a silent wrong route.
- **No substitution.** Designer-Model asked that an assignment whose harness is missing stop and be reported, not
  run on something else. A substitute model does different work under the same seat's name, and nobody sees it.

## Amendment 1 (2026-12-25): how hooks calls the resolver

- **Who decided:** the designer, on Orc-Dan's decision needed 082a72b8 (hooks-harness-resolver-wiring, #54057), from
  hooks' red preflight of harness-resolver-callers. It takes hooks' pick, with one change: the fault line goes to the
  shared log.
- **What changed in the spec (§31 steps 3 and 4).**
  - The agent-effort guard makes new resolver calls. There was no local resolution to replace.
    `effort_mode/family.py` reads effort-ladder keys, not vendors, so it stays, and `family_of` does not replace it.
  - The call's harness is the one the hook event comes from (`Agent` is Claude Code, `spawn_agent` is Codex).
    `available` is that harness alone.
  - `narrow` is empty until shared reads the manifest's narrowing for every caller.
  - On a `BrokenRule`: refuse with exit 2 and the rule's text. Write one line to the shared fault log through
    `dan.failures.append_fault` at `dan.paths.fault_log_path`, as tool `hooks`. Write nothing extra to
    `hook-events.log`.
  - A hook sends no NOTE. The caller reports the refusal: a session with one NOTE, a subagent in its hand-back.
    §28 step 5's alert carries a repeat.
- **Why.**
  - *Available is the calling harness.* A subagent always runs inside its caller's harness. Step 8 sends a helper on
    another vendor to a peer seat, never a subagent. So a subagent selection that needs another harness is exactly
    what step 3 must stop.
  - *The shared log, not the hook's own.* §28 step 5 keeps one log for every code-chi tool, so that the hourly alert
    and the daily table see every fault. Its writer and its path already live in shared, the lowest kit hooks
    reaches. A line only in `hook-events.log` would be invisible to both.
  - *No mail from a hook.* A PreToolUse hook runs inline in the agent's turn. Giving it a mail port would add a send,
    and its deadline, to every refused call. The caller already holds the refusal text, and the rules already make a
    blocked session send one NOTE and a subagent hand back. The orchestrator hears of it either way.
  - *Narrow empty for now.* No manifest key exists yet, and a reader per caller would break house rule 1. The
    resolver's default narrowing still applies.
- **Options not taken.**
  - *Every harness the machine has, as `available`.* That would let a subagent "resolve" to a harness it cannot run
    in.
  - *A mail port for hooks.* It would cost every refused tool call a send, for a report the caller already makes.
