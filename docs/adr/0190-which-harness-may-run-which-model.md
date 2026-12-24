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
