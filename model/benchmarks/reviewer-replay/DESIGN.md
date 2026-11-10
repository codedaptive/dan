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
    fingerprint.py      fingerprint, file_names, harness_texts
    modelline.py        model_line, ModelLine, FIRST_ROUND
    rewrite.py          rewrite_paths
    sandbox.py          build_profile, sandbox_argv, probe, read_allowed, per_user_dir, ProfileOverlap, PTY_RULE:
                        the run's boundary (sandbox-exec): network, home reads, writes, pseudo-terminals
    swiftshim.py        SWIFT_SHIM, install, real_swift: the `swift` first on the run's PATH that adds
                        --disable-sandbox (SwiftPM's sandbox-exec cannot nest) and --cache-path
                        "$HOME/swiftpm-cache" to build, test, run and package
    swiftpmcache.py     copy_repositories, gitconfig_text, install, left_out, without_rewrite, origin_urls: the
                        run's copy of the SwiftPM repository cache (moot-* left out) and the ~/.gitconfig that
                        points the cached package URLs at it
    cargohome.py        private_cargo_home, check_git_cache: the run's CARGO_HOME (the cargo registry and git caches)
                        and the check on its git caches
    results.py          make_dir, create, write_new, read_file: the live results folder, managed by the parent only
    ptyrefused.py       find_in_text, find_in_stream, find_in_log, outcome, result_record, PTY_REFUSED, PTY_UNCHECKED,
                        EXIT_PTY_REFUSED: classify pseudo-terminal failures in tool and process output
    setup.py            run root, containment and safe_write, agent build and tools restriction, SHA scan,
                        referenced files, verdict-only prompt, run command, env, claude binary and auth env
    warm.py             stable_root, zone_test_command, prerun_save, restore: warm builds (the fixed per-case run
                        root, the pre-run that saves a warm template, its restore into a run)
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

Runs never happen under `model/benchmarks/`. A run root is `/private/tmp/rr-<case id>-<run id>/`
(`/private/tmp/rr-<case id>/`, the stable root, with `--stable-root`, `--prerun-save` or `--warm`), outside
`~/devlop` (the zone guard treats a `.git` under `~/devlop` as an outside worktree) and on the same APFS volume, so
`cp -c` clones files copy-on-write. Nothing under `answers/` and nothing from `cases.md` is copied into a run root:
the run gets the brief (rewritten) and its order snapshot (rewritten), and nothing else from this folder. A live run
starts under `sandbox-exec` with the profile `rr/sandbox.py` builds: no outbound connection but TCP to the MiniLLM
port, name lookup and unix sockets in its own folders; no read of the home folder (this folder included) but the
toolchain, the claude binary and codeteam's zone make files; no read of `/private/tmp` outside its own folders; no
write anywhere but its run root, its temp folder, device files, the T and C folders of the per-user folder
`/private/var/folders/<..>` (Swift's build service and xcrun write there) and the pseudo-terminal devices `/dev/ptmx`
and `/dev/ttysNNN` (the product's test watcher runs tests under a pseudo-terminal); no read or write of the
`/dev/ttysNNN` that existed at setup (README.md "Run boundary").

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
  any byte of any file or harness text, the model, or the effort changes.
  `harness_texts(prompt_line, sandbox_profile, disallowed, swift_shim=SWIFT_SHIM) -> dict`: run.py's harness texts,
  named as round 1 named them: `prompt_line` (the verdict-only line), `sandbox_profile` (the profile template, which
  holds no per-run path and layer 9's stand-in in place of the terminals listed at setup), `swift_shim` (the shim template, `@REAL@` unfilled, so where swift is installed does not count),
  `disallowed_tools` (the list joined with commas).
- `build_profile(home=HOME, allowed_port=MINILLM_PORT, extra_deny=(), user_dir=None, ttys=None) -> str`
  (rr/sandbox.py): the SBPL profile.
  Layers, the last match winning: allow default; deny `network-outbound`, then allow `(remote tcp "*:<allowed_port>")`,
  the mDNSResponder socket and unix sockets under the parameters `RUN_ROOT` and `RUN_TMP`; deny every `file-write*`,
  then allow the device files (`DEVICE_WRITE_FILES`, `/dev/fd`) (the `;; 3.` comment line says layers 6-8 grant the
  run folders, the per-user T and C folders and the pty devices again); deny `file-read*` of `home`, `DENY_TREES`
  (`/private/tmp`) and `extra_deny`; allow `file-read*` of `HOME_READ_ALLOW` under `home` (`.rustup`, `.cargo/bin`,
  `.local/share/claude/versions`) and of codeteam's `zone/zone.mk`, `bin/zone-tool`, `bin/swift-test-xcode`,
  `zone/docs/`, and `share/codeteam_hang.py` (imported by `zone-tool`); allow listing of `share/` and
  `file-read-metadata` of the other folders from `home` down to them and of `/private/tmp`; allow
  `file-read*` and `file-write*` of `RUN_ROOT` and `RUN_TMP`; then a `;; 7.` comment line, `(allow file-write*
  (subpath "<user_dir>/T") (subpath "<user_dir>/C"))` (Swift's build service and xcrun write only there; `xcrun
  --show-sdk-path` and `swift --version` work with only T and C writable, K-23), directly followed by `PTY_RULE`:
  `(allow file-read* file-write* file-ioctl (literal "/dev/ptmx") (regex #"^/dev/ttys[0-9]+$"))` (openpty needs
  `/dev/ptmx` and the new `/dev/ttysNNN` read-write; reads and ioctl were already allowed by the first layer and are
  named so the line states the whole grant); last, layer 9 (K-22): a `;; 9.` comment line, then `(deny file-read*
  file-write*` with one `  (literal "<tty>")` line per tty and `)`, so the run cannot read or type into a terminal
  that existed at setup. `ttys` None gives the template: the one literal `TTY_STANDIN` (`"@TTYS@"`), valid SBPL that
  denies nothing real; it is the text the fingerprint hashes, as the swift shim's is with `@REAL@`. `ttys` `[]` gives
  the comment line and no deny block (a deny with no filter would deny every read and write). Layer 9 does not deny
  a terminal opened after setup; and a listed terminal that closes before or during the run frees its number, which
  the kernel gives to the next openpty (lowest free number first), so the run's own pty can land on a denied number
  and openpty then fails with EPERM. The harness marks a run with a matching traceback in tool output with
  `result.json` status `pty-refused`, evidence in `pty_refused`, and exit 6; it is not scored and needs a re-run with
  a fresh setup. The harness marks rather than retries: the same profile would still deny the same numbers, the kernel
  picks the next number, and the clone is no longer at the case's starting state. A retry would also silently double
  model cost; a fresh run has its own results folder and the marked run remains visible and excluded. A machine truly
  out of ptys prints the same sign, also not the model's doing. A recorded traceback printed in tool output is marked
  too: it earns a re-run mark and exclusion, never a pass. Tool results in stream lines that are not valid JSON of the
  expected shape are not read. The warm pre-run uses the same classifier on its process log: a match marks the
  template `pty-refused` and `--warm` refuses it. A partial build could otherwise spend the warm run's time cap
  compiling and be scored as a model timeout. The pre-run is not retried in place: the profile denies the same
  numbers, the kernel picks the next free one, the clone and CARGO_HOME have already moved into the template after
  its tests, and an existing template folder is never overwritten. `user_dir` None means `per_user_dir()`: the parent
  of `getconf DARWIN_USER_TEMP_DIR`, symlinks resolved, asked at the first call and cached; `RuntimeError` when getconf fails,
  prints nothing or a relative path, or the result is not under `/private/var/folders/`. Production passes home
  `/Users/bob` and port 8317; the tests pass a stand-in home, an ephemeral port and a stand-in per-user folder beside
  the home. Refuses a path holding `"` or `\`, a port outside 1..65535, a relative `user_dir`, a tty that does not
  fullmatch `TTY_RE` (`^/dev/ttys[0-9]+$`; a trailing newline included) (`ValueError`), and (`ProfileOverlap`, a
  `ValueError`) a `user_dir` whose real path equals, holds or lies inside the real path of any denied tree (home,
  `/private/tmp`, `extra_deny`): that grant would make the answers, the cases or the home folder writable.
  `existing_ttys(dev="/dev") -> list[str]`: the full paths, sorted, of the entries of `dev` named `ttys` and digits
  (not `ttysX`, `ttys1a`, `tty0`, `ptmx`); run.py passes them to build_profile at setup.
  `read_allowed(path, home=HOME, extra_deny=()) -> bool`: whether the profile lets the run read `path` (run folders
  aside). `sandbox_argv(profile, run_root, run_tmp, argv)` prefixes `sandbox-exec -f <profile> -D RUN_ROOT=...
  -D RUN_TMP=...`; `probe(profile, run_root, run_tmp, argv, ...)` runs one command under it, in a new session with
  stdin from `/dev/null`, so the probe has no controlling terminal (layer 3 allows `/dev/tty`, which would otherwise
  reach the setup's terminal past layer 9).
- `GIT = "git"`, `SAFE_FLAGS`, `filter_names(repo=None) -> list[str]`, `argv(repo, *args) -> list[str]`,
  `run(repo, *args, env=None, check=False) -> CompletedProcess` (rr/gitsafe.py): every git command the harness runs
  goes through this module, so a checkout or status on a repository the harness did not write runs nothing but git.
  `SAFE_FLAGS` is `-c core.hooksPath=/dev/null -c core.fsmonitor=false -c core.attributesFile=/dev/null -c
  submodule.recurse=false`. `filter_names(repo)` lists, sorted and once each, every filter driver configured for
  `repo` in any scope, read with `git config --null --get-regexp ^filter\.` under `SAFE_FLAGS` in this process's
  environment; with None the read runs without `-C` and with cwd `/`, so no repository is discovered from the
  process's working directory and only global and system config are read. `argv(repo, *args)` is `GIT`, `SAFE_FLAGS`, then for each filter name `-c
  filter.<name>.smudge= -c filter.<name>.clean= -c filter.<name>.process= -c filter.<name>.required=false`, then `-C
  <repo>` (left out when `repo` is None) and `args`; `ValueError` for a driver name holding `=`. `run` runs that argv
  with text output captured (`env` None: this process's). A submodule's own config is not read for filter names, so
  no harness command enters a submodule: `submodule.recurse=false` keeps checkout out, and `warm.restore`'s status
  passes `--ignore-submodules=all`. Where the repository and work tree are is left to git's discovery from `-C`;
  `warm.restore`, the one caller on a `.git` it did not write, pins both (below).
- `private_cargo_home(dest, cargo_dir) -> [TreeCopy]` (rr/cargohome.py): makes `dest` new (mode 0700) and `cp -Rc`s
  into it `<cargo_dir>/registry` and `<cargo_dir>/git`, each only when it is a real folder (a symlink is not
  followed); never `bin/` or `config.toml`. A `cargo_dir` holding neither leaves `dest` empty. `FileExistsError`
  when `dest` exists, or a copy's destination exists in any form (a symlink included). `check_git_cache(cargo_home, forbidden) -> GitCacheCheck`: per git database the
  reachable commit count, newest commit time and `leak_check` hits; the number of checkouts; the newest file
  modification time under `git/` and its path. Nothing in rr/ copies another tree's build output (a cargo-target,
  DerivedData) into a run: the run compiles cold (README.md "No build output"), but for `restore` below, which
  brings back the build output of the head's own tests from the case's warm template.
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
- `SWIFT_SHIM`, `install(root, env) -> Path`, `real_swift(path) -> str` (rr/swiftshim.py): SWIFT_SHIM is round 1's
  shim text byte for byte (646 bytes, sha256 `e13cd75c35aa...`; fingerprinted): `swift build|test|run` and `swift
  package` get `--disable-sandbox --cache-path "$HOME/swiftpm-cache"` after the subcommand (`$HOME` expanded when the
  shim runs: the run's HOME), anything else is passed through. `install` writes it to
  `<root>/shim/swift` (`safe_write`, mode 0755) with `@REAL@` replaced by `real_swift(env["PATH"])` (the first `swift`
  on the run's PATH, `/usr/bin/swift` when none) and puts `<root>/shim` first on `env["PATH"]`. `ValueError` when the
  real swift's path is relative or holds a character outside `[A-Za-z0-9/._+-]`: the template's `real=@REAL@` is
  unquoted, and quoting it would change the fingerprinted text.
- `copy_repositories(src, dst) -> [Path]` (rr/swiftpmcache.py): makes `dst` (with its parents; `FileExistsError`
  when `dst` exists) and `cp -Rc`s into it each entry of `src`, sorted, that is a real folder (not a symlink) whose
  name does not start with `moot-` (the product's own split repos, which can hold commits later than the case;
  selection by name, as round 1's copy). A missing `src` gives an empty `dst`. Returns the copies; `SetupError` with
  cp's stderr when a copy fails. `left_out(src) -> [str]`: the `moot-*` folder names it skips.
  `gitconfig_text(repos_dir) -> str`: for each entry of `repos_dir`, sorted, whose `config` has a
  `remote.origin.url` (read with `git config --file`, exit status not checked), `[url "file://<entry>"]` with
  `insteadOf = <base>.git` and `insteadOf = <base>` (`<base>` the url without a trailing `.git`): round 1's text byte
  for byte. `ValueError` when a url (as git unescapes it) or such an entry's path holds whitespace, a control
  character, `"`, `\`, `#` or `;` (gitconfig injection, or a value cut short at a comment character), and when
  `<base>` is empty (a url of just `.git`: an empty `insteadOf` would send every URL to that copy).
  `origin_urls(repos_dir) -> [(Path, str)]`: each entry and its url (`""` for none), with only the newline git
  appends cut off, so whitespace at either end of a quoted value is refused rather than trimmed away. `without_rewrite(copied, text)
  -> [Path]`: the copies `text` has no section for.
  `install(root, src) -> ([Path], str)`: `copy_repositories(src, <root>/home/swiftpm-cache/repositories)` (refused
  when that folder resolves outside `root`), then writes `gitconfig_text` of it to `<root>/home/.gitconfig` through
  `safe_write`; returns the copies and the text. `FileExistsError` from `copy_repositories` when the repositories
  folder already exists.
- `stable_root(run_base, case_id) -> (Path, RootId)` (rr/warm.py): makes `<run_base>/rr-<case_id>` (mkdir relative
  to a descriptor of the resolved run base, then opened relative to it with O_NOFOLLOW) and returns it with its
  `RootId(dev, ino)`, the made folder's fstat, a frozen dataclass compared with `==`;
  `SetupError` (from `check_run_root`, before anything is made) inside model/benchmarks or `~/devlop`,
  `FileExistsError` when the path exists (another run of the case holds it). `zone_test_command(zone) -> str`: the
  pre-run's shell string, `make --no-print-directory test-one DIR=<zone>; a=$?; if [ -d <zone>/rust ]; then make
  --no-print-directory test-one DIR=<zone>/rust; b=$?; else b=0; fi; echo "prerun exit swift=$a rust=$b"` (`<zone>`
  shell-quoted). `prerun_save(dst, argv, clone, cargo_home, env, cap_s, meta) -> dict`: makes `dst` (with its
  parents; `FileExistsError` when it exists), runs `argv` once through `run_capped` (cwd `clone`, `env`, cap
  `cap_s`) with stdout and stderr to `<dst>/prerun.log`, removes `<clone>/.claude`, renames `clone` to `<dst>/clone`
  and `cargo_home` to `<dst>/cargo-home`, and writes `<dst>/status.json`: `status`, `cap_status`, `returncode`,
  `elapsed_s`, `swift_rc`, `rust_rc`, `pty_refused` and the keys of `meta` (case, head, zone); returns it. The return
  codes come from the log's last `prerun exit swift=N rust=M` line, or are null when none. `find_in_log(data: bytes)
  -> list[str]` (rr/ptyrefused.py) decodes the raw process log as UTF-8 with replacement and applies `find_in_text`,
  keeping the first five distinct hits. The log is entirely process output: no model runs in the pre-run. A match sets
  `status` to `pty-refused` and `pty_refused` to the evidence; `cap_status` records how the capped process ended. An
  unreadable log fails closed with `status` `pty-unchecked` and `pty_refused`, `swift_rc` and `rust_rc` null.
  Otherwise `status` is the cap status and `pty_refused` is `[]`. `restore(template, clone, cargo_home, case_id, head,
  *, run_root, run_root_id, survivor_writable) -> dict` (all three keyword-only and required: guard inputs get no default):
  reads `<template>/status.json` (`SetupError` when missing, unreadable, or its case or head differs). Before copying,
  it refuses `pty-refused` and `pty-unchecked` with `SetupError`, naming the status and evidence and asking for
  `--prerun-save` with a fresh setup into a new folder (run.py exits 4). A template without pty keys is accepted
  subject to the other checks. It makes `clone`, `cargo_home` and `run_root` absolute (`os.path.abspath`; relative
  paths are accepted). The run root is never resolved (a survivor's grant covers its name); only the run base is: `base_real =
  realpath(dirname(abspath(run_root)))`. It refuses (`SetupError`) a `clone` or `cargo_home` not strictly inside the
  run root (lexically, under its absolute spelling or under `base_real/<name>`) and a staging parent `base_real` equal
  to or inside `base_real/<name>` or any `survivor_writable` folder (realpath'd); opens the run root as `<name>`
  relative to a descriptor of `base_real` with `O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC` (a symlink is `SetupError`) and
  refuses it when its fstat is not `run_root_id`; and raises `FileExistsError` when `clone` or `cargo_home` exists,
  all before anything is copied. That run-root descriptor is held to the last rename. Then it makes the staging
  folder (`tempfile.mkdtemp`, prefix `.rr-restore-`, mode 0700, in `base_real`) and `cp -Rpc`s `<template>/clone` and `<template>/cargo-home` into it
  (`SetupError` with cp's stderr when a copy fails), then refuses (`SetupError`, before any git command) a staged
  clone or staged cargo-home that is not a real folder by lstat (cp copies a template symlink as the link; `_place`
  also refuses a `src` that is not a real folder). On the staged clone: refuses (`SetupError`, before any git
  command) a `.git` that is not a real folder by lstat (a symlink or a `gitdir:` file), that holds a `commondir`
  entry, or that holds a symlink anywhere below it (`os.walk` with `followlinks=False`, every entry lstat'ed; an
  unreadable folder is refused too), then runs `checkout HEAD -- .`, `diff-index --cached --name-only -z
  --ignore-submodules=none HEAD --` (index against HEAD, gitlinks included; any output, unstripped, is a difference,
  so an all-whitespace path counts), `status --porcelain --untracked-files=no --ignore-submodules=all` and
  `rev-parse --verify HEAD`, all through `gitsafe.run` with `--no-replace-objects --git-dir=<staged clone>/.git
  --work-tree=<staged clone>` before the command, so replace refs cannot swap HEAD's objects and a `core.worktree` in
  the template's config cannot move the checkout (`SetupError` when any of them fails, the diff-index or status output
  is not empty, or HEAD is not `head`). Then it renames the staged clone to `clone` and the staged CARGO_HOME to
  `cargo_home`: from the held run-root descriptor, each folder below is opened the same way relative to the one
  above (made with `mkdir(dir_fd=)` when missing), and `os.rename(src,
  name, dst_dir_fd=)` places the tree; a symlink at any component, or a destination that is a file, a symlink or a
  non-empty folder, is `SetupError` (an empty folder is replaced). Any failure after the staging folder is made
  removes it; nothing at the run-root paths is removed. Returns the status dict.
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
[--stable-root] [--prerun-save DIR | --warm DIR]
[--cases F --answers F --team-claude D --team-moot P --run-base D --cargo-cache D --swiftpm-cache D]`

`--prerun-save` with `--warm`, or with `--live`, exits 2 before anything is made.

`--model`/`--level` default to the baseline, `gpt-6.1-sol` `xhigh`. The last seven options default to this folder's
case and answer files, team-moot's `team/claude`, `/Users/bob/devlop/team-moot/`, `/private/tmp`, `~/.cargo` and
`~/Library/Caches/org.swift.swiftpm/repositories`; order snapshots resolve from the parent of the cases file's
folder. The tests run a fixture case through them, with a stand-in cargo folder and an empty stand-in SwiftPM
repositories folder.

Default is setup-only. In order, each file written from the case or the checkout goes through `safe_write` (created
new, inside the run root, never through a symlink):
1. load the case; make the run root (`new_run_root`, or `stable_root` when `--stable-root`, `--prerun-save` or
   `--warm` is given; it is listed for clean-up only once made, so a root another run holds is never removed), the
   run temp folder `<run base>/rrt-<6 hex>` (TMPDIR and CLAUDE_CODE_TMPDIR: Claude Code on macOS ignores TMPDIR and
   wants a short folder for its sockets), `<run root>/claude-config` (CLAUDE_CONFIG_DIR) and `<run root>/home`
   (HOME); name the live results folder `rr-<case id>-<UTC %Y%m%dT%H%M%SZ>-<6 hex>`;
2. `make_clone` at `head` into the path the brief's worktree maps to; with `--warm`, `restore` of the template into
   that path and `<run root>/cargo-home` instead (`run_root` the run root, `run_root_id` the RootId stable_root
   returned in step 1, `survivor_writable` the per-user T and C folders, `SB.per_user_dir()`: checked and checked out
   in a staging folder in the run base, then renamed into place). Either way the clone's HEAD must be `head` (exit 4 otherwise);
3. `leak_check` against the answer's `later_commits` and `fix_commit`s (any hit aborts, exit 3);
4. place the order snapshot at the rewritten `order_path`;
5. build state: `private_cargo_home` at `<run root>/cargo-home` (CARGO_HOME; the registry and git caches of
   `--cargo-cache`), then `check_git_cache` (a forbidden SHA in a git database, or a file under `git/` modified at or
   after `review_start`, aborts, exit 3). No build output is copied: no `cargo-target` and no `DerivedData` from any
   worktree, so the run compiles the product cold (third-party crates from the copied registry, offline). The step
   reports whether the clone holds either and refuses (exit 4) a clone with a top-level `cargo-target` or
   `DerivedData` the reviewed head tracks nothing under. With `--warm` nothing is copied here (CARGO_HOME came back
   with the clone in step 2), `check_git_cache` runs on the restored CARGO_HOME, the report names the template's
   build output, and the untracked build-folder refusal is skipped;
6. write the rewritten brief and the prompt: the brief verbatim, a blank line, `VERDICT_ONLY_LINE` (spec "Verdict
   only");
7. build the agent file (the team-moot change-reviewer agent file with `model:`/`effort:` from `model_line` and
   `tools` through `restrict_agent_tools`) and copy, file by file into the clone's `.claude/` and never agent-memory,
   every file under the team's `rules/`, the files of each skill the frontmatter names, and the agent file of each
   agent the restricted tools name (test-runner at most);
8. for each absolute path in the brief and order that maps under the run root and does not exist: copy the original
   when it is a regular file, modified before the case's `review_start`, with no forbidden SHA prefix in it; list
   the rest as dangling warnings, and absolute paths outside the run root apart. A `--warm` run's referenced files
   come with the template (the prerun's setup copied and checked them), so step 8 finds them already there;
9. build the sandbox profile template (home `/Users/bob`, port 8317; the answers and cases folders added to its
   denied trees when the profile would otherwise let the run read them; layer 9 holds the stand-in), list the
   `/dev/ttysNNN` that exist now (`existing_ttys`), and write the same profile with layer 9 naming them to
   `<run root>/sandbox.sb` (the report gives their count), resolve the claude binary, build
   the run's environment (`run_env`: KEEP_ENV `PATH`, `USER`, `LANG` with PATH cut to the folders the profile lets the
   run read; HOME, CARGO_HOME and CLAUDE_CONFIG_DIR in the run root; RUSTUP_HOME `~/.rustup`; CARGO_NET_OFFLINE=true;
   TMPDIR and CLAUDE_CODE_TMPDIR the run temp folder; ANTHROPIC_BASE_URL MiniLLM; the zone variables; the model
   line's env; no token), install the swift shim in it (`swiftshim.install`: `<run root>/shim` first on PATH), copy
   the SwiftPM repository cache and write the run's `.gitconfig` (`swiftpmcache.install(root, --swiftpm-cache)`; the
   report gives the number of repos copied, the `moot-*` repos left out by name and the copies with no rewrite), and
   probe the profile with it, every probe from the clone, side by side: reading the answers
   file, writing beside it, writing elsewhere in /private/tmp, writing in `~/.cargo/bin`, listing `~/.ssh`,
   `~/.config/gh`, `~/Library/Developer`, `~/Library/Caches`, and `curl http://127.0.0.1:4242/` fail with "Operation
   not permitted"; reading the brief and zone.mk, `curl http://minillm.local:8317/`, `cargo --version`,
   `rustc --version`, `swift --version`, `claude --version` succeed; `make zone-test-status` in the clone reaches
   zone-tool (a read, write or connection the profile let through aborts, exit 3; any other probe not as required
   aborts, exit 4; xcrun's cache-write lines (not expected, because the profile lets the run write the per-user T
   and C folders) are left out of the judgement; each probe runs in a new session with stdin from `/dev/null`). A profile the builder refuses with `ProfileOverlap` (the per-user
   folder overlaps the answers, the cases or the home folder) aborts, exit 3;
10. write the empty MCP config and run `scan_for_shas` over the run root (outside the clone's checkout and the run's
    CARGO_HOME; the SwiftPM cache copies under the run's HOME included, because the `moot-*` filter is by folder
    name only and no other check reads them; Designer-Model's run.py (round 1's copy since 04:14) skips
    home/swiftpm-cache in this scan; this harness scans it) and `<clone>/.claude/` for
    every forbidden SHA prefix of 7 or more hex digits (any hit aborts, exit 3); a warm clone's build output is not
    scanned (the head's own tests made it);
11. fingerprint, with `harness_texts` (the verdict-only line, the profile template, the swift shim template, the
    --disallowedTools list);
12. print the command it would run (`sandbox-exec` with the profile and the RUN_ROOT and RUN_TMP parameters around the
    claude binary, `-p` with the prompt, `--agent change-reviewer`, stream-json output, strict empty MCP config,
    `--disallowedTools` for the Workflow tool and every other agent type, scrubbed environment) and record it in the
    run root's `command.json`, with the token named as added at launch and never its value, and `warm`: the
    template folder of a `--warm` run, else null (not fingerprinted).

With `--prerun-save DIR` the run then does the pre-run and stops: `prerun_save(DIR, argv, clone, cargo_home, env,
cap, {case, head, zone})` with `argv` the sandboxed `/bin/sh -c <zone_test_command(zone)>` (`sandbox_argv` with the
profile, RUN_ROOT and RUN_TMP, the run's environment, no token, no model); the report gives the status, evidence,
exit code, `swift_rc`, `rust_rc`, elapsed time and the template path. `run._prerun_outcome(st, rep) -> int` reports
and returns exit 6 for `pty-refused`, exit 5 for `pty-unchecked` (the log could not be read back), and exit 0 for
other statuses. A match can indicate a layer 9 K-22 failure or a machine out of ptys; even a recorded traceback
marks the template, and `--warm` refuses it.

Setup-only stops there. `--live` makes `/private/tmp/rr-results/rr-<case id>-<UTC time>-<6 hex>/` (named in step 1)
new (`results.make_dir`), writes
`command.json` there, opens `stream.jsonl` and `stderr.log` there itself and runs the command under `run_capped` with
them as its stdout and stderr and the token added to its environment (`auth_env`), then reads the stream and writes
`result.json` with `status` (`normal`, `error`, `timeout`, `pty-refused` or `pty-unchecked`), `cap_status`,
`returncode`, `elapsed_s`, `fingerprint`, `case`, `effort_label` and `pty_refused`. A `pty-refused` run exits 6;
`pty-unchecked` means the stream could not be read back and exits 5, as do `error` and `timeout`. The run cannot write
the folder. It is not to be used until Bob approves the case
list. Either way the run root and the run temp folder are removed afterwards unless `--keep`.

## Scoring

The replayed reviewer is asked for its verdict and findings only (spec "Verdict only"). Scoring reads only the final
verdict and findings of a `normal` run, against the case's answer: defects found, false FAILs, verdict right or
wrong. Anything the run did before its final message (tool calls, a test-runner it started) is cost and turns, not
accuracy. Only status `normal` is scored; `pty-refused` and `pty-unchecked` are not scored.
