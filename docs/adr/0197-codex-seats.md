# 0197: Codex seats

- **Status:** accepted, not built. Orc-Dan orders the lanes from it, following his split (#42047). It is the first of
  the per-harness ADRs that §31 step 10 calls for; agy and Grok Build follow.
- **Date:** 2026-12-23
- **Who decided:** Bob, in his multi-harness work order of 2026-12-22 (creator #42044): Dan runs teams on Codex, with
  one ADR per harness covering the eleven items, checked against the CLI on this Mac. The designer wrote the lines
  and made the calls listed below. They follow from §25, §31 and the house design rule.

## What changed in the spec

- **SPEC v5.5 has a new §33, "Codex seats".** It has one step for each of the eleven items:
  1. launch and resume;
  2. agent files;
  3. hooks;
  4. rules and skills;
  5. the limits where Codex has no hook;
  6. MCP;
  7. panes and mail;
  8. leads and helpers;
  9. quota stalls;
  10. transcripts and cost;
  11. install and trust.
- **§25 step 1:** the `[harness]` table gains the key `codex`.
- **§25 step 4:** Codex is named as the harness the installer adds.

## What the CLI showed (codex-cli 0.179.0, this Mac)

- **Commands:** `codex`, `codex resume <id>`, `codex queue --thread <id> --message <text>`, `codex mcp add` and
  `codex mcp remove`, `codex plugin marketplace add` and `codex plugin add`, `codex exec --json`, and the flags `-p`
  (a profile layered from `$CODEX_HOME/<name>.config.toml`), `-m`, `-C`, `-s`, `-a`, `--no-daemon` and
  `--dangerously-bypass-hook-trust`.
- **Hook events** (found in the binary): SessionStart, SessionEnd, UserPromptSubmit, PreToolUse, PostToolUse,
  PermissionRequest, PreCompact, PostCompact, SubagentStart, SubagentStop and Stop.
- **Hook trust** is kept in `config.toml`:
  - a file's hooks under `[hooks.state."<path>:<event>:<n>:<n>"]`, by path;
  - a plugin's hooks under `[hooks.state."<plugin>@<marketplace>:…"]`, by name, with a content hash.
- **Project trust** is `[projects."<path>"] trust_level = "trusted"`. Dan's checkout already has that entry.
- **Instructions:** `developer_instructions` and `model_instructions_file` are configuration keys, and `AGENTS.md`
  is the project document. Custom agents live in `.codex/agents`, and skills in `.agents/skills` and
  `$CODEX_HOME/skills`.
- **Rollouts** are `$CODEX_HOME/sessions/YYYY/MM/DD/rollout-<time>-<thread>.jsonl`, carrying `session_meta`, `model`,
  `token_count` and `rate_limits` with `used_percent`. A subagent's rollout carries its parent's thread id in its file
  name.
- **The shell's `codex`** on this Mac is an alias for `codex-home`, a wrapper that sets a model provider. The binary
  itself is at `~/.local/bin/codex`, which links to `~/.codex/packages/standalone/current/bin/codex`.

## The designer's calls, and why

- **Hooks, skills, crew agents and MCP entries ship as one Codex plugin, not as files in each folder.** Codex trusts
  a hooks file by its path, so hooks inside each request folder would need trust again in every new folder. A
  plugin's hooks are trusted once per plugin content. Mootx01's plugin already works this way for Claude Code and
  Codex from one source, and the house design rule (one home, nothing copied) asks for the same.
- **The seat's role goes in its profile's `developer_instructions`.** `model_instructions_file` would replace Codex's
  base instructions. The repository's `AGENTS.md` is the product's file, not Dan's.
- **Mail goes through `codex queue`, with typing into the pane as the fallback.** Queue is Codex's own interface to a
  running thread. Keystrokes into a pane are what loop's pane checks exist to make safe (ADR 0002).
- **Quota is read from the rollout's `rate_limits`, not from the pane.** That is a recorded number with a reset time,
  where pane text is a pattern that changes between versions.
- **Hook trust comes from one approval by a person at install, never from the bypass flag.** Codex records hook trust
  only from its own prompt. The bypass would run every enabled hook without trust, including any hook a folder
  carries, not only Dan's. This is §25 step 4's yes, applied to Codex.
- **The launch uses the binary's recorded path, never the shell alias.** On this Mac the alias adds a model provider.
  The provider a team uses is part of its setup, which is creator's, and goes in its profile, not in a wrapper Dan
  happens to find.
- **The sandbox and approval flags match a Claude Code seat's reach** (`-s danger-full-access -a never`). The zone
  guard's hooks are the walls on both harnesses. This grants no new power.

## Not settled, and who checks it

Each item below is checked in the named lane's preflight. Where the CLI differs, the lane's commit carries a
`Chose:` line, and the designer folds the result into §33.

- **runtime:** whether a Codex plugin can carry custom agents. If not, they go in `$CODEX_HOME/agents/`.
- **loop:**
  - whether `codex queue` reaches a thread running in the TUI before its next turn;
  - the Codex pane text for patrol, agent-check and the status line;
  - a command that stops one subagent. There is none in 0.179.0.
- **hooks:** whether PreToolUse fires for `apply_patch` and unified exec.
- **shared:** that rollouts are still written once Codex's SQLite history migration completes.

## Amendment 1 (2026-12-23): answers to loop #45480 and runtime #45495

**Who decided:** the designer. The capture rules are creator's (#45484): synthetic content only, and fixtures with
credentials, personal paths and account data removed.

### What changed in §33

- **Step 1, the profile check.** aimodel's staged `validate_launch` refuses `-p` for Codex ("resolve Codex
  configuration before dispatch"). Dan keeps `-p`, because it is the only way to give one seat its role and enable
  its plugin without touching every Codex session on the machine. In return, the launch check reads the named profile
  and refuses it if it holds a model, provider, fallback or profile key, as `--settings` is checked for Claude Code.
  The routing rules do not change. Creator takes the change to the policy's owner.
- **Step 2.** The crew agents' TOML comes from the agent catalog's generator (creator's). Runtime writes the seat
  profile.
- **Step 4.**
  - There is one plugin per team, not one per release. The generator writes it into the team folder at `team/codex/`,
    beside `team/claude/`, with its hooks file built from a hook-to-event map that hooks keeps.
  - It is installed as `ccdan` from a marketplace named `dan-<team>`, and enabled only in the team's seat profiles.
    A Dan hook started outside a Dan seat exits at once.
  - Loop finds the team's commands and skills in Codex's installed copy of the plugin.
- **Step 7.**
  - The scratch capture decides whether queue reaches an idle TUI thread. If it does not, an idle seat gets its mail
    typed into the pane and only a busy seat gets it queued.
  - The thread id goes in the seat's session record beside a `harness` field.
- **Step 9.** A seat switched for quota stays on the fallback harness for that session and returns at its next fresh
  start.
- **Step 10.** Codex cost is counted per turn, by `turn_context`'s model, under the family name in shared's routing
  table (`openai`).
- **Step 11.**
  - The installer is not built (`bin/ccdan:35`), so building it is a new order: one command, one step per harness
    behind one interface.
  - Until then, creator sets a Codex team up by hand.
- **Step 12 (new).** One loop lead's scratch capture answers every point left to the CLI, and the fixtures go in
  `v2/tests/fixtures/codex/`. No lane probes on its own.
- **Unchanged.** Step 8 already names stopping the whole parent turn as the gap (loop's question b).

### Why

- **One plugin per team, enabled per profile.** Codex loads every enabled plugin in every session. A machine-wide
  Dan plugin would therefore run one team's hooks in another team's seats and in sessions that are not Dan's.
- **Generated into the team folder.** Claude Code's agent files already come from the generator into `team/claude/`.
  The plugin holds the same content in Codex's form, so it has the same home and the same owner, and no lane's walls
  need widening.
- **No switch back mid-session.** It would throw away the seat's context a second time. A fresh start already rereads
  the manifest.
- **One capture.** Five points answered once, from one session, cost one run. Five lanes each probing their own
  point would cost five (rule 10).

## Amendment 2 (2026-12-23): hooks against Codex's hook schemas (Coord-hooks #45502)

**Who decided:** the designer, taking Coord-hooks' picks. They come from the schemas Codex 0.179.0 builds in.

- **Step 3, the agent-effort guard.** It moves from SubagentStart to PreToolUse on Codex's `spawn_agent` tool, as on
  Claude Code. There it can set the crew agent's model and effort through `updatedInput`. SubagentStart's output
  carries only `additionalContext`, so it cannot change them.
- **Step 3, the charter after a compaction.** It is shown at SessionStart with source `compact`, which the existing
  mode-start hook handles. PostCompact's output has no `additionalContext`.
- **Step 7.** The refocus step before a compaction is loop's prompt, as on Claude Code, where Dan has no PreCompact
  hook. Loop words it for Codex.
- **Step 5, guarding `apply_patch`.** The zone guard walls it from the paths in the patch headers until the capture
  shows whether PreToolUse fires for it.
- **Step 5, worktree events.** Codex has no WorktreeCreate or WorktreeRemove event. No Dan hook needs them, because
  Dan's tools cut and remove folders, and seats never use `--worktree`.
- **Step 12, hook trust in the capture.** The capture runs in a throwaway `/tmp` folder and may use
  `--dangerously-bypass-hook-trust`, since its only untrusted hooks are its own. Creator's #45484 is the go, so no
  separate go from Bob is needed for this probe. The rule against the bypass flag still binds seats.

## Amendment 3 (2026-12-23): Designer-Aimodel's conditions for named profiles (creator #45576)

**Who decided:** Designer-Aimodel set the conditions: an allowlist bound to the seat, no unknown, nested or inherited
routing keys, one validated snapshot launched as checked, one explicit model, and refusal tests. The designer wrote
them into §33 and drew one consequence from them, the team `CODEX_HOME`.

- **Step 1.**
  - A seat profile holds only `developer_instructions` and the team's own plugin enabled.
  - The launch check refuses a routing key in the profile or in `$CODEX_HOME/config.toml`, and any unknown or nested
    key.
  - The profile is launched under a read-only name carrying the hash of the checked bytes, and that hash is checked
    again just before the start.
  - The argv carries `-m` exactly once and no `-c`.
  - Shared's port carries a refusal test for each way around the check, and one for the clean launch.
- **Step 11.** Each Codex team gets a `CODEX_HOME` of its own, logged in once at team setup, which holds everything
  §33 places in `$CODEX_HOME`.

### Why the team `CODEX_HOME`

A Codex profile layers on `$CODEX_HOME/config.toml`, so any routing key there is inherited. On this Mac,
`~/.codex/config.toml` sets `model_provider = "cliproxy_lan"` and `model`. Under the "no inherited routing keys"
condition, every Dan seat started from the user's own Codex home would be refused. A team home with a routing-free
`config.toml` meets the condition. It also keeps the team's plugin, trust, rollouts and quota state apart from the
user's own Codex sessions and from every other team.

A team that needs a proxy to reach its models is a question for Designer-Aimodel. The proxy can never be named in a
profile or in a config the check reads.

## Amendment 4 (2026-12-23): the capture's findings, the trust state and the host proxy policy

**Who decided:**
- the designer, on loop's capture (#45620: points 1 to 5 and differences D1 to D11) and runtime's question (#45631);
- Designer-Aimodel, through creator #45604 and #45615, set the provider conditions.

### The provider (step 1)

- Routing comes only from a creator-managed policy for each host, `~/.codeteam/codex-launch-policy.toml`. It pins the
  provider name (`cliproxy_lan` on deltallm), its endpoint, its wire API, and the names of the variables that hold its
  auth and headers. The secrets are never in the file.
- The team's `config.toml` holds exactly that provider and no other routing key.
- Loop's launcher is the one trusted channel. A missing or conflicting policy, a missing variable or an unreachable
  proxy refuses, and nothing falls back to a direct login.
- This replaces amendment 3's "no routing key in `config.toml`" and its `codex login` at setup.

### Codex's own state (step 1, runtime #45631)

- Under `-p`, Codex writes hook trust and `[tui]` into the profile (D6). Dan keeps them in the team's `config.toml`,
  copied there from the one approval run, so the seat profile stays the read-only, hashed snapshot.
- A short follow-up capture shows whether Codex honours that.
- If it does not, the profile stays writable. Its hash then covers only Dan's two entries, and the check allows the
  trust tables and `[tui]` beside them.

### The capture's other findings

| Step | Finding |
|---|---|
| 1 | `-p` runs the seat embedded, with no shared server (D1). This also avoids the server's own download of a newer Codex (D11). |
| 2 | A plugin cannot carry agents. Crew agents go in `$CODEX_HOME/agents/` (D4). |
| 3 | The thread id arrives in a hook as `session_id`, and unified exec as `Bash`. A SessionEnd hook is held to 3 s (D8). |
| 4 | The marketplace needs `.agents/plugins/marketplace.json` (D7), and the cache path has a version folder (D5). The user's `~/.agents/skills` load into every seat, as `~/.claude/skills` do on Claude Code (D9). |
| 5 | PreToolUse fires for `apply_patch` and unified exec, so there is no gap. |
| 7 | Queue reaches idle threads, so pane typing is only the fallback for a failed queue call. Typing needs a 1 s pause before Enter. |
| 8 | A child rollout is named by its own thread id, with the parent in `session_meta` (D2). |
| 9 | Through the proxy, `rate_limits` is always null (D3). A quota stall is then the provider's limit error (429, or a limit message), and a reconnect loop is the API-retry wait. |
| 10 | A resume appends to the same rollout. |
| 11 | A version that differs from the install record writes one fault line and still starts the seat. |

## Amendment 5 (2026-12-23): the review record on Codex, and `write_stdin` (Coord-hooks #45718)

**Who decided:** the designer, on Coord-hooks' question and loop's capture (66298fe36,
`v2/tests/fixtures/codex/hooks/hook-events.jsonl` and the child rollouts).

**What changed:** §33 step 3 gains the review record on Codex, and step 5 names `write_stdin` as the one hook limit.

**Why:**
- On Claude Code the review record is a PostToolUse hook on the reviewer's call. It reads `Unit:` and `Review:` from
  the brief and the verdict from the return. On Codex, `spawn_agent`'s `message` is encrypted. It is encrypted in the
  hook input and in the child's own rollout (an `agent_message` with `encrypted_content`). `wait_agent` returns only
  "Wait completed.".
- SubagentStop carries `agent_type` and `last_assistant_message`, the child's final answer. So the hook reads the
  return there, with no transcript parsing. It opens `agent_transcript_path` only when that field is empty.
- `task_name` is plain text, and Codex limits it to lowercase letters, digits and underscores. The child's
  `session_meta` returns it in `agent_path`. It is the only field the lead sets that reaches the hook readable, so the
  unit and the kind travel in it as `<kind>__<unit>[__<n>]`. The unit name is slugged, which can join two units that
  differ only in punctuation inside one request. The count tolerates that.
- The unit is read today only to carry review rows forward (`lib/dan/landing/folders/reviews.py`). No gate refuses a
  call on it, so a missing name costs a blank unit, not a stop.
- `write_stdin` sends input to a shell that is already open, so no PreToolUse fires for what it types. Step 5's rule
  already covers it: the PATH shims cover commands, and a write is a named gap closed at the changed-paths check.

**Options not taken:**
- Parsing the transcript for the verdict, as Coord-hooks first proposed. SubagentStop already hands over the same
  text.
- Making the reviewer echo `Unit:` and `Review:` in its return. That changes the catalog's review format on every
  harness for one harness's gap, and it relies on the reviewer copying the lines.

## Amendment 6 (2026-12-23): hook trust, after loop's follow-up capture (loop #45729)

**Who decided:** the designer, on loop's follow-up capture (31603c7c3, `v2/tests/fixtures/codex/plugin/trust-followup`
and its panes).

**What the capture showed:**
- With the trust tables and `[tui]` in the team's `config.toml` and only Dan's two entries in the profile, a `-p` seat
  shows no trust prompt, its hooks fire, and Codex leaves the profile untouched.
- When a trust prompt does appear, answering it writes a new 0600 profile holding the trust tables and renames it
  over the old one. This happens even to a chmod 444 file, with no error.

**What changed in §33:**
- **Step 1:** amendment 4's fallback (a writable profile) is removed, because the main design holds. The step says a
  file mode protects nothing, so the hash check before launch is the guard. Setup records the hash of the installed
  plugin's hooks file beside the trust it copies. The launch check hashes it again and refuses a mismatch as
  `codex-trust-stale`, so a seat never starts into a prompt. Loop never answers a prompt it finds in a pane, and writes
  `codex-trust-prompt`.
- **Step 11:** the upgrade that brings changed hooks installs the plugin, runs the approval, copies the trust and
  records the new hash before any seat starts on it. The stale bullet saying a proxy team cannot name its proxy in
  `config.toml` is removed, since amendment 4 put the host policy's provider there.
- **Step 12:** the follow-up is done.

**Why Dan hashes the hooks file itself:** Codex's own `trusted_content_hash` uses an algorithm Dan does not own. A hash
of the installed file's bytes, taken at approval, tells the launch check the same thing with nothing guessed.

**Option not taken:** letting a seat answer the prompt. That would rewrite the profile mid-session, and a seat would
be approving hooks that no person approved.

## Amendment 7 (2026-12-23): what the team's `config.toml` may hold (shared #46832)

**Who decided:** the designer, on shared's request after Kong's severity 1 check of codex-readers (dc1bd7c8f on
zone/shared).

**What was wrong:** the steps disagreed with each other.
- Step 1 let the team's `config.toml` hold only the provider, the hook trust tables and `[tui]`.
- Step 11 also writes project trust and `check_for_update_on_startup = false` there.
- Step 4 keeps the plugin disabled there.
- Step 6 adds MCP servers there.

The launch check follows step 1, so a team set up exactly as step 11 says was refused at every launch.

**What changed in §33:**
- Step 1 lists the full allowlist, each entry tied to the step that writes it:
  - the provider;
  - the trust tables for this team's plugin;
  - `[tui]`;
  - `[projects."<path>"]` holding only `trust_level = "trusted"`, for a path inside the team root;
  - `check_for_update_on_startup = false`;
  - `[plugins."ccdan@dan-<team>"]` holding only `enabled = false`;
  - `[mcp_servers.<name>]` tables.

  Anything else is refused.
- Step 11's sentence on the team's `config.toml` now points at that list.

**Why these, and why MCP entries unjudged:** the allowlist exists to keep routing in the host policy (Designer-Aimodel's
conditions, creator #45576, #45604, #45615). None of these entries is a routing key. Project trust is narrowed to the
team root, and the update flag to `false`, because those are the only values setup writes. The plugin entry is
narrowed to this team and to `false`, so a second plugin, or this one enabled for every Codex session, is refused.
MCP entries carry server commands, not model routing, and step 6 lets the installer add any server the seats need,
so their contents are not checked here.

## Amendment 8 (2026-12-24): the compaction send and the crew agent check (loop #48151)

Step 7 was silent on two points loop met while building compaction recognition. Both of loop's picks are taken.

- **A bare `/compact`, then the resume line as queued mail.** Claude Code's compaction command carries the Refocus
  keep line, and its resume line names `.claude/commands/recover-from-compact.md`. Codex's `/compact` takes no
  argument, as the recorded pane shows. So loop sends it bare, and the seat recovers from its handoff, as on Claude
  Code. The resume line goes through `codex queue`, which runs it as the next turn (step 7). It names the recover
  command in the plugin's installed copy, where step 4 says loop finds the team's commands, because a Codex seat has
  no `.claude/` folder.
- **The same expected agents, found where Codex keeps them.** `check_agents.py` looked for `.md` agents beside the
  session. A Codex crew's agents are TOML files in the team's `$CODEX_HOME/agents/` (step 2), since a plugin's
  `agents/` folder is never loaded (D4). The list of what to expect stays the one the manifest gives, so both
  harnesses check one list. Only the place and the file form change. A missing file or a missing key is the same
  report as a missing agent.

## Amendment 9 (2026-12-24): where the expected agents come from (loop #48309)

Loop built the check (zone/loop 6189abde7) with the expected list taken from the team catalog the manifest names,
`claude_source` and its `agents/<agent>.md`, each matched by TOML `name`. That is the one source step 2 renders both
harnesses' agents from, so step 7 now names it in place of "the manifest's list". One change to what loop built: a
team with no `claude_source` went unchecked with no word (`session_agent_file.py:27`). An unchecked team is not a
team whose agents are all there, so the check writes one fault line saying it could not check (§28 step 1: missing
evidence never counts as a pass). Loop owes that line.

## Amendment 10 (2026-12-24): slash commands are typed (loop #48349)

Kong's check on loop's compact-send read step 7 as "queue every body to a Codex seat". Step 7's queue rule was
written for mail. It did not say what a slash command is, and loop's capture settles it: `/compact` works when
typed, and every queued turn in the rollouts is a model turn, so a queued `/compact` would reach the model as text.
Step 7 now says slash commands are typed into the pane and mail is queued. This clarifies the spec where it was
silent, and does not change a ruling, so it is the designer's to make.

## Amendment 11 (2026-12-24): Dan's commands are queued as mail (loop #48491)

Kong read amendment 10's "loop types a slash command" as covering Dan's own commands too: refocus,
prepare-for-compact, start-clean and seat-resume. Those exist only as files in the team plugin. Codex has no slash
form for a plugin command, so typing `/refocus` would do nothing a queued turn does not. Step 7 already says loop
words the refocus step for Codex. So step 7 now types only the slash commands Codex itself defines, and queues
Dan's commands as mail naming the installed file (loop's codex-refresh-bodies, zone/loop 3f356da48). The ambiguity
was the designer's wording in amendment 10.

## Amendment 12 (2026-12-27): where the hooks-file hash lives (runtime #60463)

**Who decided:** the designer, on runtime #60463 (answered #60481); shared built it (codex-hooks-sha-field,
849cc90af).

**What changed in §33 step 1:** amendment 6 said setup records the hooks-file hash "beside the trust". The trust sits
in the team's `config.toml`, whose allowlist (amendment 7) refuses any other key, so the text had no home for the
hash. It now names one: `hooks_sha256` under `[codex]` in the team's `install.toml`, written by the approval run
that copies the trust and read through the install record by the launch check. A record with no hash refuses as
`codex-trust-stale`, like a mismatch.

**Why:** the install record already holds what setup installed, and the launch check already reads it. Keeping
`config.toml` to Codex's own keys keeps amendment 7's allowlist closed.

**Option not taken:** a key in `config.toml`. Codex owns that file's schema, and an extra key would open the
allowlist.
