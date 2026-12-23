# Model routing: which model may run in which harness, checked after every override

Designer-Dan2x, 2026-12-23. Creator #2541, through Orc-Dan2x #2543: fold Designer-Model's staged AImodel routing rules
into the multi-harness design that Dan 2.x copies from Dan 1.x (Bob's multi-harness work order of 2026-12-22). The
appendices below are the copy builders work from: the staged policy's rules (Appendix A), its test cases (Appendix B)
and the work order's rules 2 and 3 (Appendix C). Nothing outside this repository is needed. This is the design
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
   harness, and the two talk through Dan's messages (Appendix C, rule 3). A cross-harness child is refused.
5. **An agy-only assignment stops; it never falls back.** When a seat or role needs agy and agy is missing, not
   executable, or ends with a non-zero exit, the assignment stops and Dan reports it to the orchestrator with the
   reason. It is not retried, and it does not move to another harness or model. Appendix C's rule 2 (fallback is a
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
- **The policy is pure code:** the family table and the route check (Appendix A: the route, settings
  and launch checks) go in one pure package, in shared's walls, called by the runtime, the hooks
  and the loop. The agy launcher is an adapter behind the processes port. Appendix B's cases become its unit
  tests.

## 3. Done

1. Every route that Appendix B refuses is refused by Dan, at the step in §2 where it would enter.
2. An agy-only assignment with agy unavailable stops and is reported, and nothing else runs in its place.
3. A seat whose model doesn't belong to its harness is refused at start (the work order's "Done means").

## Appendix A. The staged policy's rules (AImodel's narrowed table)

These are Designer-Model's staged rules for AImodel, copied whole. They are rule 6's narrowing for AImodel: in
Claude Code and Codex they allow only GPT models. The general table of rule 1 also allows Claude models in Claude
Code. Error texts are given in quotes; a refusal raises an error carrying that text.

**Names.**
- **Harnesses:** `claude`, `codex`, `agy`.
- **A GPT model** fully matches `gpt-(6.3-astra|6.1-(sol|terra))`, then optionally `(low)`, `(medium)`, `(high)` or
  `(xhigh)`, then optionally `[1m]`. So `gpt-6.1-sol(xhigh)[1m]` passes, while `gpt-6.2-sol` and `gpt-6.1-sol(neon)`
  don't.
- **An agy model** is one of `gemini-4-neon-<e>` or `gemini-helium-<e>`, where `<e>` is `low`, `medium`, `high` or
  `xhigh`: eight strings.
- **The agy roles** (AImodel): `request-lead-neon`, `port-coder-neon`, `security-reviewer`.

**route(harness, model, role, fallback, parent).** It checks one resolved route. `parent` is the harness of the seat
that started this one, or none for an independent seat.
1. A harness not in the three is refused: "unrecognized harness". A model that is not a string is refused: "missing
   model".
2. With a parent, the parent must equal the harness: "cross-harness child".
3. In `agy`, there must be no fallback: "agy cannot fall back". The model must be an agy model: "unknown agy model".
   For an agy role, the model must be `gemini-4-neon-high`: "unexpected primary for Neon seat".
4. In `claude` or `codex`, an agy role is refused: "this role requires agy". The model must be a GPT model: "only an
   explicit approved GPT model is allowed". A fallback, if given, must be a GPT model: "invalid fallback".

**validate_settings(values).** It walks a settings value (a manifest table, the launch environment, `--settings`
JSON) through every nested table and list. Each key is lowercased, with `-` read as `_`.
- A key `model`, `fallback`, `fallbackmodel` or `primary`, or one ending `_model` or `_fallback`, gives
  `route("claude", value)`. So `CLAUDE_CODE_SUBAGENT_MODEL` and `ANTHROPIC_DEFAULT_OPUS_MODEL` are checked.
- A key `availablemodels`, `allowedmodels` or `models` must hold a list, else "unrecognized model list". Each entry
  gives `route("claude", entry)`.
- Any other value is walked in turn.

**validate_launch(harness, argv, env, role, parent).** It runs just before Dan starts a resolved Claude Code or Codex
command line.
1. The harness must be `claude` or `codex`: "use the dedicated agy launcher".
2. `validate_settings(env)`.
3. Read `argv` up to a bare `--`. An option may carry its value after `=` or as the next word.
   - `--model`, `-m` or `--fallback-model` gives `route(harness, value, role, parent)`. `--model` and `-m` count as a
     selected model.
   - In `claude`, `--settings` must carry inline JSON starting with `{`: "resolve settings files before dispatch". The
     JSON must be an object, "settings must be an object", and goes through `validate_settings`.
   - `--agents`, `--model-override`, `--model-provider`, `--fallback` or `--review-model` is refused: "unresolved
     override".
   - In `codex`, `--config`, `-c`, `--profile`, `-p`, `--oss` or `--local-provider` is refused: "resolve Codex
     configuration before dispatch".
   - Any other word starting with a single-dash `-m`, `-c` or `-p` is refused: "ambiguous launch flag".
4. Exactly one model must be selected: "one explicit model required".

**run_agy(role, brief, workdir).** This is the only way an agy role starts.
1. The role must be an agy role: "unknown agy role". The model is `gemini-4-neon-high`, checked with
   `route("agy", model, role)`.
2. `~/.local/bin/agy` must be a regular file, not a link, and executable: "agy unavailable". No process is started.
3. The environment is `HOME`, `USER`, `LANG` and `TMPDIR` from the caller where set, and
   `PATH=/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin`. Nothing else is passed.
4. The command is `agy --model gemini-4-neon-high --effort high --sandbox --output-format json`, then
   `--mode plan` for `security-reviewer`, then `--print "<the role's agy agent file>\n\nAssignment\n<brief>"`. It runs in
   `workdir` with no shell.
5. A non-zero exit raises "agy stopped with exit code <n>". There is no retry and no fallback.

## Appendix B. The test cases

Each row is one call and its expected answer, copied from the staged `check_routes.py`. "Good" is the harness's one
approved launch: `--model gpt-6.3-astra` in `claude`, and `-m gpt-6.3-astra` in `codex`. The bad models are `neon`,
`helium`, `gemini-pro-orchestrator-neon`, `unknown`, `gpt-6.2-sol`, `gpt-6.1-sol(neon)` and the eight agy models.

| # | Call (for both `claude` and `codex` unless named) | Expected |
|---|---|---|
| 1 | `validate_launch(h, good, {})` | accepted |
| 2 | `validate_launch(h, [flag, m], {})` for each bad model `m` | refused |
| 3 | `validate_launch(h, good + ["--fallback-model=" + m], {})` for each bad model | refused |
| 4 | `validate_launch(h, good, {"CLAUDE_CODE_SUBAGENT_MODEL": m})` for each bad model | refused |
| 5 | `validate_settings({"lane_class": {"x": {"model": m}}})` for each bad model | refused |
| 6 | `route(h, "gpt-6.3-astra", fallback=m)` for each bad model | refused |
| 7 | `validate_launch(h, good, {}, parent="agy")` | refused (cross-harness child) |
| 8 | `validate_launch(h, good, {}, role="security-reviewer")` | refused (role requires agy) |
| 9 | `validate_launch(h, [], {})` | refused (no model) |
| 10 | `validate_launch(h, good + good, {})` | refused (two models) |
| 11 | `codex`: `validate_launch("codex", ["-m", "gpt-6.3-astra", "-c", 'model="gemini-helium-high"'], {})` | refused |
| 12 | `claude`: `validate_launch("claude", ["--model", "gpt-6.3-astra", "--settings", '{"model":"gemini-helium-high"}'], {})` | refused |
| 13 | `route("agy", m, parent="agy")` for each of the eight agy models | accepted |
| 14 | `route("agy", "gpt-6.3-astra")` | refused |
| 15 | `route("agy", "gemini-4-neon-high", fallback="gpt-6.3-astra")` | refused |
| 16 | `run_agy("security-reviewer", "test", workdir=".")` with no agy file | refused, and no process is started |
| 17 | `run_agy("security-reviewer", "test", workdir=".")`, agy present, the process exits 1 | error naming exit code 1; the process ran once, as `~/.local/bin/agy`, with no shell |

## Appendix C. The multi-harness work order's rules 2 and 3

Copied from Bob's work order of 2026-12-22 ("Dan runs teams on Codex, agy and Grok Build as well as Claude Code"),
"The rules this adds":

> 2. **Fallback is a harness switch.** A seat's fallback is another model in that model's own harness: a GPT seat
>    stuck on quota may come back as Claude in Claude Code. It's the quota-stall rule: the switch happens at once and
>    is reported.
> 3. **Helpers.** Inside one harness, a seat uses that harness's own helpers (Claude Code's subagents, Codex's). A
>    helper on another vendor's model runs as a **peer seat in that vendor's harness**, and the two seats talk
>    through Dan's messages. That cross-harness messaging is the new area. It comes last (order of work, step 6).

Rule 5 of §1 narrows rule 2: an agy-only assignment never falls back.
