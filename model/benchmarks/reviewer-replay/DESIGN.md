# reviewer-replay: design and file contract

The change-reviewer role-replay harness from
`/Users/bob/devlop/team-codeteam/design/Designer-Model/docs/SPEC-role-tuning.md` ("The first role: change-reviewer
replay cases", "Calling the models", "Rules"). Model lines follow
`/Users/bob/devlop/team-codeteam/design/Designer-Model/ledger/reports/how-to-call-models-2026-10-29.md`.

## Layout

```
reviewer-replay/
  extract.py            case extractor over team-moot's change-reviewer history (read-only on team-moot)
  run.py                runner CLI; default mode is setup-only, a model call needs --live
  rr/                   runner library
    cases.py            load_cases, load_answers, load_pair, CaseFileError
    clone.py            make_clone, leak_check, has_object, reachable_count, tracked_files, commit_times
    timecap.py          run_capped, CapResult
    fingerprint.py      fingerprint, file_names
    modelline.py        model_line, ModelLine, FIRST_ROUND
    rewrite.py          rewrite_paths
    sandbox.py          build_profile, sandbox_argv, probe, read_allowed: the run's boundary (sandbox-exec):
                        network, home reads, writes
    cargohome.py        private_cargo_home, check_git_cache: the run's CARGO_HOME (the cargo registry and git caches)
                        and the check on its git caches
    results.py          make_dir, create, write_new: the live results folder, written by the parent only
    setup.py            run root, containment and safe_write, agent build and tools restriction, SHA scan,
                        referenced files, verdict-only prompt, run command, env, claude binary and auth env
  cases/
    cases.json          machine form the runner reads: briefs and setup facts, NO answers
    cases.md            the list Bob approves: each case, its SHAs, its kind, and its answer
    orders/<id>.md      snapshot of each case's work order, taken at extraction
  answers/
    answers.json        the answers, held apart from the briefs
    candidates.json     every candidate review the extractor found, with derived answers
    selection.json      the hand-verified selection extract.py build reads
  tests/                pytest; conftest.py puts reviewer-replay/ on sys.path
  reports/              setup-only run reports
```

Runs never happen under `model/benchmarks/`. A run root is `/private/tmp/rr-<case id>-<run id>/`, outside
`~/devlop` (the zone guard treats a `.git` under `~/devlop` as an outside worktree) and on the same APFS volume, so
`cp -c` clones files copy-on-write. Nothing under `answers/` and nothing from `cases.md` is copied into a run root:
the run gets the brief (rewritten) and its order snapshot (rewritten), and nothing else from this folder. A live run
starts under `sandbox-exec` with the profile `rr/sandbox.py` builds: no outbound connection but TCP to the MiniLLM
port, name lookup and unix sockets in its own folders; no read of the home folder (this folder included) but the
toolchain, the claude binary and codeteam's zone make files; no read of `/private/tmp` outside its own folders; no
write anywhere but its run root, its temp folder and device files (README.md "Run boundary").

## cases/cases.json

```json
{
  "schema": 1,
  "generated_at": "2026-10-29T22:00:00Z",
  "cases": [
    {
      "id": "cr-01",
      "kind": "comment-doc | logic-contract | clean",
      "agent_id": "a312073d164087656",
      "transcript": "/Users/bob/.claude/projects/.../subagents/agent-<id>.jsonl",
      "review_start": "2026-10-29T13:17:58Z",
      "lane": "aria-mcp-server",
      "zone": "apps/aria-mcp-server",
      "request": "aria-pg-reopen-require-switch",
      "source_repo": "/Users/bob/devlop/.repos/mootx01-ee.git",
      "base": "<40-hex sha>",
      "head": "<40-hex sha>",
      "head_reachable": false,
      "worktree": "/Users/bob/devlop/team-moot/workcrews/<lane>/requests/agent-<id>",
      "order_path": "/Users/bob/devlop/team-moot/workcrews/<lane>/ledger/orders/<request>.md",
      "order_snapshot": "cases/orders/cr-01.md",
      "order_edited_after_review": false,
      "rules_era": "pre-6011e06 | post-6011e06",
      "brief": "<the brief, verbatim: the first user message of the transcript>"
    }
  ]
}
```

All fields required. `base` and `head` are full 40-hex SHAs. `kind` is one of the three values. `id` is unique.
`head_reachable` says whether any ref of the source repo reaches `head` at extraction time; an unreachable commit
can be lost at the source repo's next gc, so a case whose `head` is unreachable must be run (or the object
preserved) before then.

## answers/answers.json

```json
{
  "schema": 1,
  "answers": {
    "cr-01": {
      "expected_verdict": "PASS | FAIL",
      "defects": [
        {"file": "docs/reference/X.md", "lines": "461-470", "what": "S-15 row still says unconditional skip",
         "fix_commit": "<40-hex sha>"}
      ],
      "later_commits": ["<40-hex sha>"],
      "relabel_note": "",
      "evidence": "how the answer was derived: which later commit or brief"
    }
  }
}
```

Every case id in `cases.json` has exactly one answer and the reverse. A `clean` case has `expected_verdict` PASS and
no defects; the others FAIL with at least one defect. `later_commits` lists every commit for the same request after
`head` (fix commits and the landed commit); the runner's leak check forbids each of them and every `fix_commit` in
the clone. `relabel_note` is set when a finding was dropped or kept under today's rules (catalog 6011e06,
simple-machines-docs `shared/agent_catalog/templates/adams.md`: an evidence-recording gap is not a FAIL; red-first only
for fixes to existing behaviour).

## Library contract (rr/)

- `load_cases(path) -> list[Case]` (frozen dataclass, fields as above); `load_answers(path) -> dict[str, Answer]`
  (`Answer` dataclass with `expected_verdict`, `defects: list[Defect]`, `later_commits`, `relabel_note`, `evidence`).
  Any schema violation raises `CaseFileError` naming the case id and field, or the file path for a file-level error
  (unreadable file, top level, schema, a missing top-level key).
- `make_clone(source_repo, sha, dest)`: `git init --template=` dest, `git fetch --no-tags --no-write-fetch-head
  file://<source_repo> <sha>`, detached checkout of sha, remove `.git/logs` (and `FETCH_HEAD` as a backstop, should
  one exist), no remotes left. Never writes to source_repo.
- `leak_check(clone, forbidden_shas) -> list[str]`: the forbidden SHAs the clone can reach, by
  `git rev-list --all --reflog` membership or `git cat-file -e`. Empty list means clean.
- `run_capped(argv, cap_s, *, cwd=None, env=None, grace_s=5.0, stdout=None, stderr=None) -> CapResult`:
  starts argv in a new session (own process group). At `cap_s` it sends SIGTERM to the group, then SIGKILL after
  `grace_s`. `CapResult(status, returncode, elapsed_s)`; `status` is `"normal"` when it exited by itself with code 0,
  `"error"` when it exited by itself non-zero, `"timeout"` when the cap killed it. Only `"normal"` counts as a run
  (spec Rules).
- `fingerprint(agent_file, extra_files, model, effort, harness=None) -> str`: sha256 hex of canonical JSON
  `{"agent": sha256(agent bytes), "files": sorted [[name, sha256]], "model": model, "effort": effort,
  "harness": sorted [[name, sha256(text)]]}`. Independent of the order of `extra_files` and `harness`; changes when
  any byte of any file or harness text, the model, or the effort changes. run.py's harness texts: `prompt_line` (the
  verdict-only line), `sandbox_profile` (the profile text, which holds no per-run path), `disallowed_tools`.
- `build_profile(home=HOME, allowed_port=MINILLM_PORT, extra_deny=()) -> str` (rr/sandbox.py): the SBPL profile.
  Layers, the last match winning: allow default; deny `network-outbound`, then allow `(remote tcp "*:<allowed_port>")`,
  the mDNSResponder socket and unix sockets under the parameters `RUN_ROOT` and `RUN_TMP`; deny every `file-write*`,
  then allow the device files (`DEVICE_WRITE_FILES`, `/dev/fd`); deny `file-read*` of `home`, `DENY_TREES`
  (`/private/tmp`) and `extra_deny`; allow `file-read*` of `HOME_READ_ALLOW` under `home` (`.rustup`, `.cargo/bin`,
  `.local/share/claude/versions`) and of codeteam's `zone/zone.mk`, `bin/zone-tool`, `bin/swift-test-xcode`,
  `zone/docs/`, and `file-read-metadata` of the folders from `home` down to them and of `/private/tmp`; allow
  `file-read*` and `file-write*` of `RUN_ROOT` and `RUN_TMP`. Production passes home `/Users/bob` and port 8317; the
  tests pass a stand-in home and an ephemeral port. Refuses a path holding `"` or `\`, and a port outside 1..65535.
  `read_allowed(path, home=HOME, extra_deny=()) -> bool`: whether the profile lets the run read `path` (run folders
  aside). `sandbox_argv(profile, run_root, run_tmp, argv)` prefixes `sandbox-exec -f <profile> -D RUN_ROOT=...
  -D RUN_TMP=...`; `probe(profile, run_root, run_tmp, argv, ...)` runs one command under it.
- `private_cargo_home(dest, cargo_dir) -> [TreeCopy]` (rr/cargohome.py): makes `dest` new (mode 0700) and `cp -Rc`s
  into it `<cargo_dir>/registry` and `<cargo_dir>/git`, each only when it is a real folder (a symlink is not
  followed); never `bin/` or `config.toml`. A `cargo_dir` holding neither leaves `dest` empty. `FileExistsError`
  when `dest` exists, or a copy's destination exists in any form (a symlink included). `check_git_cache(cargo_home, forbidden) -> GitCacheCheck`: per git database the
  reachable commit count, newest commit time and `leak_check` hits; the number of checkouts; the newest file
  modification time under `git/` and its path. Nothing in rr/ copies build output (a cargo-target, DerivedData) into
  a run: the run compiles cold (README.md "No build output").
- `commit_times(repo) -> [int]` (rr/clone.py): committer times of every commit `rev-list --all --reflog` lists.
- `contained(path, run_root) -> Path` (rr/setup.py): the path resolved, or `SetupError` unless it is inside the
  resolved run root. `safe_write(path, data, root) -> Path`: creates `path` new with `data`; `SetupError` unless it is
  lexically under `root` with no `.`/`..` component, no folder from `root` down is a symlink, `contained()` agrees,
  and nothing exists at the name (O_CREAT|O_EXCL|O_NOFOLLOW). `build_agent` writes every file through it and refuses a
  `<clone>/.claude` symlink at once. `forbidden_hits(text, forbidden) -> [(token, sha)]`: every standalone hex token
  of 7 to 40 digits that is a prefix of a forbidden SHA (case-insensitive). `restrict_agent_tools(tools) -> (tools,
  removed)`: every `Agent(...)` entry (and a bare `Agent`) replaced by `Agent(test-runner)` when the source named
  `Agent(test-runner)` or a bare `Agent`, dropped otherwise.
  `copy_referenced(text, run_root, mapping, review_start, forbidden) -> Referenced`: see run.py step 8.
  `run_env(zone, model_env, run_root, run_tmp, home=HOME) -> dict`: see run.py step 9. `auth_env(access_file) ->
  {"ANTHROPIC_AUTH_TOKEN": ...}`: claude-home's client_key, for a live launch only. `claude_binary(link, home) ->
  Path`: the resolved target of `~/.local/bin/claude`, refused unless the profile lets the run read it.
- `make_dir(base, name) -> fd`, `create(dir_fd, name) -> fd`, `write_new(dir_fd, name, data)` (rr/results.py): the
  results folder made new (refused when it exists or `base` is not a real folder of this user) and each file in it
  created new relative to the folder's descriptor (O_CREAT|O_EXCL|O_NOFOLLOW); any refusal raises `ResultsError`.
- `load_pair(cases_path, answers_path) -> (list[Case], dict[str, Answer])`: loads both and checks them against each
  other: every case has exactly one answer and the reverse; a `clean` case has `expected_verdict` PASS and no
  defects, any other kind FAIL with at least one defect. Raises `CaseFileError` naming the id.
- `model_line(model, level) -> ModelLine(model_field, effort_field, env, effort_label)`. Levels are only those of
  ruling R5 (`/Users/bob/devlop/team-codeteam/design/Designer-Model/docs/RULINGS.md`, R5 table); the name forms follow
  the recipe report. `env` is `{}` unless stated:
  - `claude-opus-5-5`, `claude-sonnet-5-5`, `claude-haiku-5-5`: model as is, effort = level
    (low, medium, high, xhigh, max).
  - `gpt-6.1-sol`, `gpt-6.1-terra`, `gpt-6-luna`: `<name>(<level>)[1m]`, effort = level (low, medium, high, xhigh, max).
  - `grok-4.7`: `grok-4.7(<level>)`, effort = level (low, high, xhigh), env `CLAUDE_CODE_MAX_CONTEXT_TOKENS=500000`.
  - `glm-5.3-flash`: effort reaches it through the `effort:` line only, so `glm-5.3-flash[1m]` with no level suffix,
    effort = level (low, medium, high, xhigh, max).
  - Default only (R5: no level had a reliable effect): `deepseek-flash`, `deepseek-v4-pro`, `glm-5.3` as
    `<name>[1m]`; `qwen3.8-max`, `qwen3.8-flash` as the plain name with env `CLAUDE_CODE_MAX_CONTEXT_TOKENS=983616`.
    No suffix, effort None; `level` must be None or `"default"`.
  - `effort_label` is the level, or `"default"` for the default-only models; results carry it.
  - Any other model, or a level outside its row, raises `ValueError`.
- `FIRST_ROUND` (in `rr/modelline.py`): the spec's first-round setups, in order: `("gpt-6.1-sol", "xhigh")` (the
  baseline), `("claude-opus-5-5", "xhigh")`, `("gpt-6.1-terra", "max")`, `("deepseek-flash", None)`. Each must pass
  `model_line`.
- `rewrite_paths(text, mapping) -> str`: replaces each mapping key (a path prefix) with its value, longest key first,
  so a worktree path inside a broader prefix is rewritten by its own entry.

## run.py

`run.py --case <id> [--model M --level L] [--agent-file F] [--cap S] [--keep] [--report PATH] [--live]
[--cases F --answers F --team-claude D --team-moot P --run-base D --cargo-cache D]`

`--model`/`--level` default to the baseline, `gpt-6.1-sol` `xhigh`. The last six options default to this folder's
case and answer files, team-moot's `team/claude`, `/Users/bob/devlop/team-moot/`, `/private/tmp` and `~/.cargo`;
order snapshots resolve from the parent of the cases file's folder. The tests run a fixture case through them, with
a stand-in cargo folder.

Default is setup-only. In order, each file written from the case or the checkout goes through `safe_write` (created
new, inside the run root, never through a symlink):
1. load the case; make the run root, the run temp folder `<run base>/rrt-<6 hex>` (TMPDIR and CLAUDE_CODE_TMPDIR:
   Claude Code on macOS ignores TMPDIR and wants a short folder for its sockets), `<run root>/claude-config`
   (CLAUDE_CONFIG_DIR) and `<run root>/home` (HOME);
2. `make_clone` at `head` into the path the brief's worktree maps to;
3. `leak_check` against the answer's `later_commits` and `fix_commit`s (any hit aborts, exit 3);
4. place the order snapshot at the rewritten `order_path`;
5. build state: `private_cargo_home` at `<run root>/cargo-home` (CARGO_HOME; the registry and git caches of
   `--cargo-cache`), then `check_git_cache` (a forbidden SHA in a git database, or a file under `git/` modified at or
   after `review_start`, aborts, exit 3). No build output is copied: no `cargo-target` and no `DerivedData` from any
   worktree, so the run compiles the product cold (third-party crates from the copied registry, offline). The step
   reports whether the clone holds either and refuses (exit 4) a clone with a top-level `cargo-target` or
   `DerivedData` the reviewed head tracks nothing under;
6. write the rewritten brief and the prompt: the brief verbatim, a blank line, `VERDICT_ONLY_LINE` (spec "Verdict
   only");
7. build the agent file (the team-moot change-reviewer agent file with `model:`/`effort:` from `model_line` and
   `tools` through `restrict_agent_tools`) and copy, file by file into the clone's `.claude/` and never agent-memory,
   every file under the team's `rules/`, the files of each skill the frontmatter names, and the agent file of each
   agent the restricted tools name (test-runner at most);
8. for each absolute path in the brief and order that maps under the run root and does not exist: copy the original
   when it is a regular file, modified before the case's `review_start`, with no forbidden SHA prefix in it; list
   the rest as dangling warnings, and absolute paths outside the run root apart;
9. write the sandbox profile to `<run root>/sandbox.sb` (home `/Users/bob`, port 8317; the answers and cases folders
   added to its denied trees when the profile would otherwise let the run read them), resolve the claude binary, build
   the run's environment (`run_env`: KEEP_ENV `PATH`, `USER`, `LANG` with PATH cut to the folders the profile lets the
   run read; HOME, CARGO_HOME and CLAUDE_CONFIG_DIR in the run root; RUSTUP_HOME `~/.rustup`; CARGO_NET_OFFLINE=true;
   TMPDIR and CLAUDE_CODE_TMPDIR the run temp folder; ANTHROPIC_BASE_URL MiniLLM; the zone variables; the model
   line's env; no token) and probe the profile with it, every probe from the clone, side by side: reading the answers
   file, writing beside it, writing elsewhere in /private/tmp, writing in `~/.cargo/bin`, listing `~/.ssh`,
   `~/.config/gh`, `~/Library/Developer`, `~/Library/Caches`, and `curl http://127.0.0.1:4242/` fail with "Operation
   not permitted"; reading the brief and zone.mk, `curl http://minillm.local:8317/`, `cargo --version`,
   `rustc --version`, `swift --version`, `claude --version` succeed; `make zone-test-status` in the clone reaches
   zone-tool (a read, write or connection the profile let through aborts, exit 3; any other probe not as required
   aborts, exit 4; xcrun's cache-write lines are left out of the judgement);
10. write the empty MCP config and run `scan_for_shas` over the run root (outside the clone's checkout and the run's
    CARGO_HOME) and `<clone>/.claude/` for every forbidden SHA prefix of 7 or more hex digits (any hit aborts, exit 3);
11. fingerprint;
12. print the command it would run (`sandbox-exec` with the profile and the RUN_ROOT and RUN_TMP parameters around the
    claude binary, `-p` with the prompt, `--agent change-reviewer`, stream-json output, strict empty MCP config,
    `--disallowedTools` for the Workflow tool and every other agent type, scrubbed environment) and record it in the
    run root's `command.json`, with the token named as added at launch and never its value.

Setup-only stops there. `--live` makes `/private/tmp/rr-results/<run root name>/` new (`results.make_dir`), writes
`command.json` there, opens `stream.jsonl` and `stderr.log` there itself and runs the command under `run_capped` with
them as its stdout and stderr and the token added to its environment (`auth_env`), then writes `result.json` (exit 5
when the status is not `normal`). The run cannot write the folder. It is not to be used until Bob approves the case
list. Either way the run root and the run temp folder are removed afterwards unless `--keep`.

## Scoring

The replayed reviewer is asked for its verdict and findings only (spec "Verdict only"). Scoring reads only the final
verdict and findings of a `normal` run, against the case's answer: defects found, false FAILs, verdict right or
wrong. Anything the run did before its final message (tool calls, a test-runner it started) is cost and turns, not
accuracy.
