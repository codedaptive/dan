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

   | Family (manifest name) | Model strings (a full match) | Harnesses (route name) |
   |---|---|---|
   | OpenAI GPT (`gpt`) | Appendix A's GPT pattern: `gpt-(6.3-astra\|6.1-(sol\|terra))`, optional `(<effort>)`, optional `[1m]` | Claude Code (`claude`), Codex (`codex`) |
   | Neon and Helium (`agy`) | the eight agy models: `gemini-4-neon-<effort>`, `gemini-helium-<effort>` | agy (`agy`) only |
   | Claude (`claude`) | `claude-` followed by lowercase letters, digits, `-` and `.`, or the alias `opus`, `sonnet`, `haiku` or `fable`, each with optional `[1m]` | Claude Code (`claude`) |
   | Grok (`grok`) | the strings listed in `install.toml`'s `[grok] models`, taken from the installed CLI at init | Grok (`grok`) only |

   - **Effort.** `<effort>` is `low`, `medium`, `high` or `xhigh`. Each family has one form. A GPT model carries it in
     parentheses, as `gpt-6.1-sol(high)`, and never as a `-high` suffix. An agy model's effort is the last part of its
     name, as `gemini-4-neon-high`. A Claude model carries none in the string: its effort is the launch's
     `--effort`.
   - **Grok** runs only in the native `grok` harness (herdr-core §17.9, ADR 2083). Until init has recorded the
     installed CLI's model list in `[grok] models`, every Grok string is refused.
   - A model string no row matches is refused.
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
   would pick the model later is resolved into the line first, or checked where it lies and the seat refused.
   - **Checked where it lies** (runtime #3144). The launch reads each settings file the seat will load: the seat
     folder's `.claude/settings.json` and `.claude/settings.local.json`, and `settings.json` in the Claude config folder
     unless the seat runs isolated. The launch exports' `CLAUDE_CONFIG_DIR` takes precedence over the launching
     process environment's value, even when the export is empty. An absent or empty selected value uses `~/.claude`;
     a relative value is resolved against the seat's working folder (hooks #6151). Every model one names, in a model key or in the environment it sets, goes through the family table
     and the team's list. One that fails refuses the seat. A file that passes is left as it is: it is not written into
     the line.
   - **The seat's own `--agent` front matter is not a launch source.** The line's `--model` outranks it for the seat.
     The front-matter models of the agents a seat starts are checked when each subagent starts (§2).
4. **A child stays in its parent's harness.** A subagent, lead or helper runs in the harness of the seat that
   started it, on a model that harness allows. A helper on another family's model is a peer seat in that family's
   harness, and the two talk through Dan's messages (Appendix C, rule 3). A cross-harness child is refused.
4a. **Claude helpers of a Codex seat run as `claude -p`** (Bob, creator #20000, 2026-12-29; ADR 2083). The one
   exception to rule 4: when a seat runs on `codex`, every subagent, lead or helper on a Claude model runs as its own
   `claude -p` process in the Claude Code harness, with its model checked as in rule 2. No Claude model ever runs
   through the Codex harness, retries and fallbacks included. Every other cross-harness child is still refused.
4b. **A native CLI that cannot run is reported, never replaced** (Bob, creator #20000). When `codex`, `agy`, `grok` or
   `claude` (for rule 4a) is missing, not executable, or fails to start, Dan reports it unavailable to the
   orchestrator with the reason. The assignment does not move to another harness or model (rule 5 for every family).
4c. **The reported model is checked** (Designer-Dan #20147, 1.x decision grok-reported-model-check: grok 2.0.31 with
   no model selected answered on `claude-sonnet-5-5`). The agy and grok drivers always pass the resolver's model
   explicitly, and after the first turn read the model the CLI reports (grok's `modelUsage`, proven on `grok-4.7`). A
   family other than the selected one stops the assignment with a fault to the orchestrator; it is never a pass.
   agy 1.6.5 reports no answering model, only an echo of the selected one: a matching echo is accepted as the
   first-turn check, recorded as evidence kind `selection-echo`; a missing or different echo stops the assignment.
   Once agy reports the answering model, the check moves to it (Designer-Dan #20315, 1.x decision agy-selection-echo).
   Shared's `check_reported_model` compares the assigned and reported model families, using the supplied Grok model
   list, and returns a mismatch when the assigned family is unknown or differs. This helper alone does not perform the
   first-turn read or record selection-echo evidence.
5. **An agy-only assignment stops; it never falls back.** When a seat or role needs agy and agy is missing, not
   executable, or ends with a non-zero exit, the assignment stops and Dan reports it to the orchestrator with the
   reason. It is not retried, and it does not move to another harness or model. Appendix C's rule 2 (fallback is a
   harness switch) applies to every other family. It never applies to an agy-only assignment.
6. **A team may narrow the table, never widen it.** The narrowing is data in the manifest, and the route check takes
   it as an optional argument. With no `[routing]` table, every row of rule 1 applies.

   ```toml
   [routing]
   families = ["gpt", "agy"]
   agy_roles = ["request-lead-neon", "port-coder-neon", "security-reviewer"]
   agy_role_model = "gemini-4-neon-high"
   fallback_families = ["gpt"]
   ```

   - `families`: the families this team allows. A model of any other family is refused, even in a harness its row
     allows. When absent, every family is allowed.
   - `agy_roles`: the roles that must run in agy, refused in any other harness. When absent, no role is bound to agy.
   - `agy_role_model`: the one model those roles run on. When absent, they still run only in agy, on any agy model
     the team allows.
   - `fallback_families`: the families a fallback may use. When absent, it is `families`.
   - A family name rule 1 doesn't list is a manifest error, named at read time. A list can only take away.

   AImodel's narrowing is the block above: GPT in Claude Code and Codex, its three agy roles on
   `gemini-4-neon-high`, and GPT-only fallback. Setting it in AImodel's manifest is creator's, as team setup.
7. **The agy launch is narrow.** It runs agy itself (the real file, not a link) with no shell, a minimal environment
   (`HOME`, `USER`, `LANG`, `TMPDIR` and a fixed `PATH`), no proxy credentials and no caller flags. Its instructions
   come from the role's agy agent file, and `--sandbox` is always set. A review role runs agy in plan mode.

## 2. Where Dan checks it

- **At launch:** the runtime checks each seat's resolved launch line, environment and settings just before it starts
  the seat. A refusal names the seat, the model, the source that set it and the harnesses that family allows.
  - The check has one home, the pure `dan.model.check_launch(seat, argv, env, settings, *, routing, role,
    settings_files)`. It takes no model parameter: the model comes from the sources it walks. It raises `ModelRefused` carrying the text, the model and the source. Settings files come in
    already read, so the function reads no file itself.
  - The source is the place that set the model: an environment key, `--model`, `--settings` with its key, or a
    settings file as `<path> (<key>)`. This holds also for a seat with no model of its own: when the walk finds a
    refused model, the refusal names the environment key or file that set it. A launch line with no `--model` reads
    `refused --model: one explicit model required` (rule 3), even when the environment or a settings file sets an
    allowed model. The refusal always names the model the source set, never the seat's own configured model when the
    two differ.
  - A refusal that is not about the model names the flag or key that caused it: an unresolved override such as
    `--agents`, an ambiguous launch flag such as codex `-c`, or a settings key whose structure is refused, such as
    an unrecognized model list. When another flag or key caused the refusal, it never reads `refused --model`.
  - A line that breaks rule 3's count with a second `--model` names that second flag as the source:
    `refused --model (second): one explicit model required`, or `missing model` when the second `--model` has no
    value. A line with no `--model` at all keeps `refused --model: one explicit model required`. A lone `--model`
    with no value reads `refused --model: missing model`, and so does `--model ""`: an empty value is no value.
    A line with more than one fault is refused at the first one in line order, and the reason names that one:
    `--model "" --model claude-opus-5-5` reads `refused --model: missing model`.
  - **Which source is named** when two set a model: the line's model flags win over the environment keys, and the
    environment keys win over inline `--settings`. Runtime exports `CODETEAM_MODEL` as a copy of `--model`, so a
    refused `--model` reads `--model`.
  - An empty or blank value in an environment key or a settings key sets no model and is skipped. Runtime exports
    `CODETEAM_MODEL` empty for a seat with no model.
- **At a subagent start:** the hook that already sees each `Agent` or `Task` call checks every model source the
  child has, as rule 2 says ("each one"), and not only the one that wins:
  - the model the call gives;
  - the agent file's model;
  - `CLAUDE_CODE_SUBAGENT_MODEL` when it is set.

  If any of them is refused, the start is refused, even when that source is not the model Claude Code would run.
  The refusal names the source that failed.
  - **A plugin agent** (a name with `:`, `<plugin>:<agent>`) is checked the same way. Its agent file is
    `<installPath>/agents/<agent>.md`, where `<installPath>` is the plugin's entry in
    `plugins/installed_plugins.json` in the Claude config folder (`CLAUDE_CONFIG_DIR`, else `~/.claude`; the file
    `team_memory` already reads for the memory plugin). A
    plugin agent whose file cannot be found or read is refused, naming the plugin.
  - **A bake-off is checked too** (hooks #3158). A `bakeoff-worker` keeps the model it is given, instead of having it
    dropped, because a bake-off compares models. That model is still routed. One the harness does not allow, or that
    the team's list leaves out, refuses the start. This holds when `CLAUDE_CODE_SUBAGENT_MODEL` is also set: both
    are checked, and the start is refused when either fails. It is also refused when the override names a different
    model from the one given, even when both pass, because the bake-off would then run the override and compare the
    wrong model. The refusal names both. The two are compared as written: an alias such as `opus` and a full name
    such as `claude-opus-5-5` are different models here, since a bake-off compares exact models and Dan holds no
    table of what an alias resolves to. This replaces the zone spec's earlier line that a bake-off is never
    refused for its model.
  - **`fable` is a Claude alias.** Claude Code's `Agent` tool accepts it beside `opus`, `sonnet` and `haiku`, so the
    Claude row names it (rule 1).
- **At a `/model` switch:** the loop reads each turn's model from the transcript, as it already does for the
  effort mode. A model the seat may not run stops that seat and is reported. The loop doesn't change it back on its
  own.
- **At a retry, resume or fallback:** the new launch line goes through the launch check.
  - A fallback model named in a launch line, such as `--fallback-model`, runs in that launch's harness. So it must be
    a model that harness allows, and route refuses it otherwise.
  - A harness switch (Appendix C, rule 2) is not an in-line fallback. It is a new launch in the other harness, with
    its own line, checked on its own here.
- **Built so far:** `dan.model.model_families.MODEL_FAMILIES`, `dan.model.route.route`,
  `dan.model.validate_settings.validate_settings` and `dan.model.validate_launch.validate_launch` provide the pure
  family, route, settings and launch checks. The three checks accept optional `routing=` manifest data.
  Runtime `write_launch_script` calls the launch and settings checks before writing a Claude launch script, including
  for resume. It checks the resolved line, exported environment, inline settings and applicable settings files;
  `settings.local.json` is omitted when the script removes it, and the home settings file is omitted for an isolated
  team. A refused seat keeps its session ID, other selected seats can still launch, and `codeteam launch` exits
  non-zero. The loop checks each seat's fresh or resumed launch line, environment and settings before its start
  claim. A refused seat is not started and its mail stays queued; the orchestrator is notified once of a refusal
  other than its own. At a `/model` switch the loop currently checks the transcript model against the Claude harness;
  background work holds the stop, which the loop retries. The agy launcher and other call sites remain separate work.
  Runtime's `settings_files(files, config_folder, cwd, isolate)` reads the seat's `.claude/.gitignore` and uses
  `dan.manifest.settings_files` to list candidates. It skips missing files and paths already seen after resolution,
  and returns each remaining path with its parsed JSON or read/parse error. The generated launch script removes
  `.claude/settings.local.json` when deleting ASCII whitespace from `.claude/.gitignore` leaves exactly `*`. The
  reader's Python whitespace stripping also recognizes Unicode whitespace, so the two checks can differ.
- **The policy is pure code:** the family table and the route check (Appendix A: the route, settings
  and launch checks) go in one pure package, in shared's walls, called by the runtime, the hooks
  and the loop. The agy launcher is an adapter behind the processes port. Appendix B's cases become its unit
  tests, run under AImodel's `[routing]` block.
- **The package holds only rule 1's general table.** A team's narrowing is manifest data under rule 6, read by the
  program and passed to the check. No team's list is fixed in the package. So AImodel's narrowing (GPT only, its
  three agy roles, GPT-only fallback) lives in AImodel's manifest, and a team with no `[routing]` may run Claude in
  Claude Code.

## 3. Done

1. Every route that Appendix B refuses is refused by Dan, at the step in §2 where it would enter.
2. An agy-only assignment with agy unavailable stops and is reported, and nothing else runs in its place.
3. A seat whose model doesn't belong to its harness is refused at start (the work order's "Done means").

## Appendix A. The staged policy's rules (AImodel's narrowed table)

These are Designer-Model's staged rules for AImodel, copied whole. They are what the general check gives under
AImodel's `[routing]` block (rule 6). In Claude Code and Codex they allow only GPT models, because AImodel's
`families` leaves out `claude`. With no `[routing]`, rule 1 also allows Claude models in Claude Code. Dan builds the
general check, with rule 1's table and rule 6's argument. It doesn't port the staged file's hard-coded lists as the
whole rule. Error texts are given in quotes; a refusal raises an error carrying that text. A refusal that comes from
a team's narrowing, not from the table, names the `[routing]` key that refused it.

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
- A key `availablemodels`, `available_models`, `allowedmodels`, `allowed_models` or `models` must hold a list
  (so `available-models` and `allowed-models` are checked too), else "unrecognized model list". Each entry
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

Each row is one call and its expected answer, copied from Designer-Model's staged test cases. "Good" is the harness's one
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
