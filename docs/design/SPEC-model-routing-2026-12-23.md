# Model routing: which model may run in which harness, checked after every override

Designer-Dan2x, 2026-12-23. Creator #2541, through Orc-Dan2x #2543: fold Designer-Model's staged AImodel routing rules
(omega `~/scratch/aimodel-openai-ay3yigbq/harness_policy.py`, `check_routes.py`) into the multi-harness design that
Dan 2.x copies from Dan 1.x (`~/devlop/WO-dan-multi-harness-2026-12-22.md`, its "dan-2x" section). This is the design
only: nothing is activated or restarted, and release priorities stay as they are. Dan 1.x had published no
multi-harness phase when this was written. When it does, the copy keeps these rules and records only what differs.
The record of why is ADR 2011.

## 1. The rules

1. **Each model family runs only in its own harnesses.** Dan holds one table, as plain data:

   | Family | Harnesses |
   |---|---|
   | OpenAI GPT (`gpt-6.3-astra`, `gpt-6.1-sol`, `gpt-6.1-terra`) | Claude Code, Codex |
   | Neon and Helium (`gemini-4-neon-<effort>`, `gemini-helium-<effort>`) | agy only |
   | Claude | Claude Code |
   | Grok | Grok Build |

   A model the table doesn't list is refused. The effort, as `(medium)` or `-high`, and the `[1m]` context mark are
   part of the model string. The family is read from the string before them.
2. **The resolved model is checked, after every override.** What runs is the model left once every source has been
   applied, so Dan checks that model, never only the manifest's. The sources are:
   - the manifest (`model`, `lane_model`, `orc_model`, a seat's own `model`);
   - the agent file's front matter;
   - the implicit defaults in the launch environment: `ANTHROPIC_DEFAULT_OPUS_MODEL`, `_SONNET_MODEL`,
     `_HAIKU_MODEL`, `ANTHROPIC_SMALL_FAST_MODEL` and `CLAUDE_CODE_SUBAGENT_MODEL`, and every key ending `_model` or
     `_fallback`;
   - the `--settings` JSON, and Codex's `-c`, `--profile` and `--config`;
   - a subagent's model;
   - a `/model` switch in a running seat;
   - a retry or resume;
   - a fallback.

   Each one gives the family table's harness check, and the team's own list where it has one (rule 6).
3. **One explicit model per launch, with nothing left to resolve.** A launch line carries exactly one `--model`, and
   at most one fallback model, both checked. A settings file, a Codex profile or config, or an agent override that
   would pick the model later is resolved into the line first, or refused.
4. **A child stays in its parent's harness.** A subagent, lead or helper runs in the harness of the seat that
   started it, on a model that harness allows. A helper on another family's model is a peer seat in that family's
   harness, and the two talk through Dan's messages (multi-harness rule 3). A cross-harness child is refused.
5. **An agy-only assignment stops; it never falls back.** When a seat or role needs agy and agy is missing, not
   executable, or ends with a non-zero exit, the assignment stops and Dan reports it to the orchestrator with the
   reason. It is not retried, and it does not move to another harness or model. Multi-harness rule 2 (fallback is a
   harness switch) applies to every other family. It never applies to an agy-only assignment.
6. **A team may narrow the table, never widen it.** The manifest may list the models and roles a team allows. AImodel
   allows only the GPT models in Claude Code and Codex, plus its three agy roles (`request-lead-neon`,
   `port-coder-neon` and `security-reviewer`, on `gemini-4-neon-high`). For AImodel, a fallback must also be a GPT
   model. A role a team assigns to agy is refused in any other harness.
7. **The agy launch is narrow.** It runs agy itself (the real file, not a link) with no shell, a minimal environment
   (`HOME`, `USER`, `LANG`, `TMPDIR` and a fixed `PATH`), no proxy credentials and no caller flags. Its instructions
   come from the role's agy agent file, and `--sandbox` is always set. A review role runs agy in plan mode.

## 2. Where Dan checks it

- **At launch:** the runtime checks each seat's resolved launch line, environment and settings just before it starts
  the seat. A refusal names the seat, the model, the source that set it and the harnesses that family allows.
- **At a subagent start:** the hook that already sees each `Agent` or `Task` call checks the resolved model the
  child will run: the agent file's model, or `CLAUDE_CODE_SUBAGENT_MODEL` when it is set.
- **At a `/model` switch:** the loop reads each turn's model from the transcript, as it already does for the
  effort mode. A model the seat may not run stops that seat and is reported. The loop doesn't change it back on its
  own.
- **At a retry, resume or fallback:** the new launch line goes through the launch check.
- **The policy is pure code:** the family table and the route check (`route`, `validate_launch` and
  `validate_settings` in the staged file) go in one pure package, in shared's walls, called by the runtime, the hooks
  and the loop. The agy launcher is an adapter behind the processes port. The staged `check_routes.py` cases become
  its unit tests.

## 3. Done

1. Every route that `check_routes.py` refuses is refused by Dan, at the step in §2 where it would enter.
2. An agy-only assignment with agy unavailable stops and is reported, and nothing else runs in its place.
3. A seat whose model doesn't belong to its harness is refused at start (multi-harness "Done means").
