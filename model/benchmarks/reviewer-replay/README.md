# reviewer-replay

The change-reviewer role-replay harness: each case is a past change-reviewer brief, run again on a fresh clone of the
reviewed commit (or, with `--warm`, a restored warm template of that clone), and scored against what happened next.
Spec:
`/Users/bob/devlop/team-codeteam/design/Designer-Model/docs/SPEC-role-tuning.md`, sections "The first role:
change-reviewer replay cases" (what a case is, how its answer is derived, "Verdict only"), "Calling the models"
(model lines and the time cap) and "Rules" (answers out of reach, fingerprints, only normal runs count, no live
team). Model lines follow ruling R5 (`docs/RULINGS.md`) and `ledger/reports/how-to-call-models-2026-10-29.md`. The
file contract is [DESIGN.md](DESIGN.md).

## Commands

Run from the worktree root with Homebrew python (`/opt/homebrew/bin/python3`).

Build the case list (read only on team-moot; see `extract.py --help`):

```
python3 model/benchmarks/reviewer-replay/extract.py candidates [--since 2026-10-28T18:19Z]
python3 model/benchmarks/reviewer-replay/extract.py build --select answers/selection.json
```

`candidates` lists every change-reviewer review since the cutoff, with setup facts and a derived answer, into
`answers/candidates.json`; `build` writes `cases/cases.json`, `cases/orders/<id>.md`, `answers/answers.json` and
`cases/cases.md` from the hand-verified selection.

Set up one case without calling a model (the default mode):

```
python3 model/benchmarks/reviewer-replay/run.py --case cr-13 --report model/benchmarks/reviewer-replay/reports/setup-only-cr-13.md
```

Options: `--model M --level L` (default `gpt-6.1-sol xhigh`, the baseline; `--level default` for the R5 default-only
models), `--agent-file F` (an instruction variant to build from instead of team-moot's change-reviewer), `--cap S`
(default 3600), `--keep` (leave the run root), and `--cases`, `--answers`, `--team-claude`, `--team-moot`,
`--run-base`, `--cargo-cache` (the cargo folder whose `registry/` and `git/` are copied into the run's CARGO_HOME,
default `~/.cargo`), `--swiftpm-cache` (the SwiftPM repositories folder whose third-party repos are copied into the
run's HOME, default `~/Library/Caches/org.swift.swiftpm/repositories`) to point the setup at other inputs (the tests
use them for a fixture case). Warm builds ("Warm builds" below): `--stable-root` (run root `<run base>/rr-<case>`,
one run per case at a time, so a warm build made at that path is reused), `--prerun-save DIR` (no model: build and
test the zone at head under the sandbox, then move the clone and CARGO_HOME into DIR as the case's warm template) and
`--warm DIR` (start from that template instead of a fresh clone and a cold build); `--prerun-save` with `--warm` or
with `--live` is refused (exit 2). The setup makes
`/private/tmp/rr-<case>-<run id>/` (`/private/tmp/rr-<case>/` with any of the three warm options) and a short temp
folder `/private/tmp/rrt-<hex>/`, clones the reviewed head (or restores the warm template), runs
the leak check, places the order, makes the run's own HOME and CARGO_HOME (the cargo registry and git caches copied
in and checked; no build output is copied, so the run compiles the product cold, unless `--warm`), writes the rewritten brief and the
verdict-only prompt, installs the agent with its rules, skills and test-runner, copies the files the brief names
when that is safe, writes the sandbox profile, installs the swift shim first on the run's PATH, copies the SwiftPM
repository cache into the run's HOME with a `.gitconfig` that points the cached package URLs at it, probes the profile,
scans for forbidden SHA prefixes, fingerprints the setup, prints the command a live run would start, and removes
both folders. Exit 3 means a leak was found and the run aborted. `reports/setup-only-cr-13.md` is a full transcript
of one setup.

**`--live` is not to be used until Bob approves the case list** (`cases/cases.md`). It runs the printed command under
the time cap. This process, not the run, makes `/private/tmp/rr-results/rr-<case>-<UTC %Y%m%dT%H%M%SZ>-<6 hex>/`
new (its own name, so warm runs of a case on the one stable run root never share a results folder), writes
`command.json` and `result.json`, and creates `stream.jsonl` and `stderr.log`, which it hands to the run as its stdout
and stderr (rr/results.py). Only status `normal` counts as a run; `pty-refused` (exit 6) and `pty-unchecked`
(stream could not be read back, exit 5) are not scored.

## Verdict only

The replayed reviewer returns PASS or FAIL with its findings and starts no coders (spec "Verdict only"). The prompt is
the case brief verbatim, a blank line, and `VERDICT_ONLY_LINE` (rr/setup.py): "Return your verdict (PASS or FAIL) and
your findings only. Do not start agents for rework; you may start test-runner." The line is in the fingerprint.
Scoring reads only the final verdict and findings (DESIGN.md "Scoring").

What enforces it, and what does not:
- Enforced by the setup and checked in every setup: the built agent's `tools` names `Agent(test-runner)` and no other
  agent (any other `Agent(...)` entry of the source, or a bare `Agent`, is removed and listed in the report), and only
  test-runner's agent file is installed beside it.
- Passed to Claude Code, not proven without a model call: that an agent run with `--agent` can spawn only the agent
  types its `tools` names, and that `--disallowedTools Workflow,Agent(general-purpose),Agent(Explore),...` (the
  built-in agent types and any other agent file the clone carries) holds under `--permission-mode bypassPermissions`.
  A live run's transcript records every Agent call, so a breach is visible after the fact.

## Run boundary

Where the answers live: `answers/answers.json` (and `answers/candidates.json`, `answers/selection.json`,
`cases/cases.md`). None of it is copied into a run root; a run gets the rewritten brief, the rewritten order snapshot
and the referenced files that pass the checks below. Run roots are refused inside `model/benchmarks/` and `~/devlop`.

**The sandbox.** A live run starts under `sandbox-exec -f <run root>/sandbox.sb` (rr/sandbox.py), which applies to
the whole process tree it starts: claude, every Bash command and every subagent. The profile starts from
`(allow default)` and then, the last matching rule winning:
- **Network.** Denies every outbound connection, then allows TCP to port 8317 on any host (MiniLLM is
  `minillm.local:8317`; SBPL takes only `*` or `localhost` as a host and refuses a literal address with "host must be
  * or localhost"), the mDNSResponder socket `/private/var/run/mDNSResponder` (name lookup, `.local` names included),
  and unix sockets inside the run root and run temp folder. Every other port, loopback included, is refused (the live
  moot estate on `127.0.0.1:4242` among them); port 8317 is allowed on every host, localhost included. Unix sockets
  outside the run folders (an ssh-agent socket) are refused, and so is every other remote host and port (GitHub,
  crates.io).
- **Writes.** Denies every write, then allows the device files a shell writes to (`/dev/null`, `/dev/zero`,
  `/dev/tty`, `/dev/stdout`, `/dev/stderr`, `/dev/dtracehelper`, `/dev/fd/`), the run root and the run temp folder
  (the parameters RUN_ROOT and RUN_TMP) and the T (temp) and C (cache) folders of the per-user folder, the parent of
  `getconf DARWIN_USER_TEMP_DIR`, symlinks resolved (`/private/var/folders/<..>/T` and `/C`). Swift's build service
  and xcrun write there whatever TMPDIR says, and every swift build in a run fails without it; they write only there
  (`xcrun --show-sdk-path` and `swift --version` work with only T and C writable), so the per-user folder itself and
  its other folders (`0/` among them) stay unwritable. The profile builder refuses (exit 3) a per-user folder that
  equals, holds or lies inside the home folder, `/private/tmp` or the answers and cases folders. Then the
  pseudo-terminal devices, read, write and ioctl: `/dev/ptmx` and every `/dev/ttys*` (`/dev/ttys` and digits). The
  product's test watcher (`scripts/moot-test-idle-watch.py`) runs tests under a pseudo-terminal, and openpty opens
  `/dev/ptmx` and the new `/dev/ttysNNN` read-write. Last, read and write of every `/dev/ttysNNN` that existed at
  setup are denied again (the terminals of Bob's other sessions; the setup lists them and the report gives the count).
  Nothing else: not `~/.cargo`, not `~/Library`, not the results folder.
- **Reads.** Denies the whole home folder `/Users/bob` (this harness and its answers, every worktree, ledger and
  repo under `~/devlop`, `~/.claude`, `~/.ssh`, `~/.config`, `~/Library`, `~/.cargo`, the moot estates, everything),
  all of `/private/tmp` (other run roots and results folders, Claude Code's shared `/private/tmp/claude-<uid>`), and
  the answers and cases folders when they sit elsewhere. Then allows reads again of exactly `~/.rustup`
  (RUSTUP_HOME), `~/.cargo/bin` (the rustup proxies), `~/.local/share/claude/versions` (the claude binary), and
  codeteam's `zone/zone.mk`, `bin/zone-tool`, `bin/swift-test-xcode`, `zone/docs/` (what the clone's `make` reads
  through `MAKEFILES`), and `share/codeteam_hang.py` (imported by `zone-tool`), plus listing of `share/` and stat
  (not listing) of the other folders above them and of `/private/tmp`; and the run root and
  run temp folder. The pseudo-terminal rule also names reads of `/dev/ptmx` and `/dev/ttys*`, which the first allow
  already gave; the terminals that existed at setup are unreadable (the last rule).

The profile file a run gets differs from the text the fingerprint hashes in one place: the fingerprint takes the
profile template, whose last rule names the stand-in `@TTYS@` in place of the terminals listed at setup, so the
fingerprint does not depend on which terminals were open. Round 2's profile template differs from round 1's, so
round-2 fingerprints are a new set, not comparable with round 1's.

**The run's build state is its own.** HOME is `<run root>/home`, CARGO_HOME `<run root>/cargo-home`,
CLAUDE_CONFIG_DIR `<run root>/claude-config`, TMPDIR and CLAUDE_CODE_TMPDIR the run temp folder; RUSTUP_HOME is
`~/.rustup`, read only. The setup copies `~/.cargo/registry` and `~/.cargo/git` into the run's CARGO_HOME with
`cp -Rc` (copy-on-write; over four cr-13 setups on 2026-10-30, 8.5 to 16.9 s for the 0.9 GiB registry and 4.9 to
23.8 s for the 1.0 GiB git cache, by machine load), never `~/.cargo/bin` or `~/.cargo/config.toml`, and sets
CARGO_NET_OFFLINE=true (the profile refuses crates.io anyway). `~/.cargo/git` holds git databases of the product's
dry-run split repos (moot-core and others), so the setup checks each copied database for every forbidden SHA and
refuses the run (exit 3) when a database holds one or any file under `git/` was modified at or after the review start
(cargo's checkout folders name commits their database may no longer hold, so they are dated by file time, as the
referenced files are). The network is closed, so SwiftPM resolves third-party packages from a copy of the machine's
SwiftPM repository cache: the setup copies each folder of `~/Library/Caches/org.swift.swiftpm/repositories`
(`--swiftpm-cache`) into `<run root>/home/swiftpm-cache/repositories` with `cp -Rc` (rr/swiftpmcache.py), all but
symlinks, plain files and the `moot-*` folders. Those are the product's own split repos, which can hold commits later
than the case; they are picked out by folder name, as round 1's copy does. SwiftPM still fetches from a package's URL
when its cache holds the repository, so the setup writes the run's `~/.gitconfig` (`<run root>/home/.gitconfig`) with
one `[url "file://<copy>"]` block per copied repo, sending its origin URL, with and without `.git`, to the copy. It
refuses (exit 4) a URL or copy path holding whitespace, a control character, `"`, `\`, `#` or `;`, any of which could
break out of the gitconfig line or cut the URL short, and a URL that is just `.git`, whose bare form would be an
empty rewrite matching every URL. The setup report lists how many repos were copied, the `moot-*`
repos left out and the copies with no origin URL (no rewrite). The run reads no shared build cache under the home
folder and writes none there; it can read and write the per-user T and C folders under `/private/var/folders/<..>`
(xcrun's lookup cache, the Swift build service's caches), which every process of the user shares ("Not covered"
below).

**No build output: the run compiles cold.** The setup copies no `cargo-target` and no `DerivedData` into the clone,
from any worktree, and refuses (exit 4) a clone with a top-level `cargo-target` or `DerivedData` the reviewed head
tracks nothing under. The one exception is a `--warm` run (below), which starts from build output the head's own
tests made in a fresh clone of the head. The run builds everything it builds from nothing, in the clone: third-party crates from the
sources in its CARGO_HOME, offline (CARGO_NET_OFFLINE=true), and the product's crates and Swift packages from the
checkout. The reasons:
- The worktrees that hold build output (the case's own, the lane's exchange worktree) built it after the reviewed
  head, so it can carry the later fix compiled: test binaries, objects, dep-info naming the later sources. A
  later-added test is named after its file (`tests/serde.rs` builds `debug/deps/serde-<hash>`), so no reading of the
  head's names can tell it from a third-party crate's artifact.
- Nothing in it would be reused. Cargo fingerprints a registry crate by the path of its source, which lies under the
  run's own CARGO_HOME, so a copied third-party artifact compiles again ("Dirty itoa v1.0.18: the path to the source
  changed", on a scratch crate, 2026-10-30); SwiftPM ties a build to its folder (codeteam zone/zone.mk:16-17).
- The clone's `make warm` (codeteam zone/zone.mk:58-61) cannot bring one in either: the run's environment has no
  CODETEAM_SWT or CODETEAM_EXCHANGE (the sources of zone.mk's WARM_FROM), and whatever source it is given, the
  profile refuses reads of every worktree under the home folder.

The cost is in "Known limits": a review spends part of its time cap compiling.

**Warm builds** (rr/warm.py). A warm template takes that compile out of the run. `--prerun-save DIR` does the whole
setup on the stable run root `/private/tmp/rr-<case>/`, then, with no model and no token, runs in the clone under the
run's profile and environment and the time cap `make --no-print-directory test-one DIR=<zone>`, then the same for
`<zone>/rust` when the zone has a Rust port, then prints `prerun exit swift=<a> rust=<b>`. It removes the installed
`.claude/`, moves the clone and CARGO_HOME into `DIR` (renames: `DIR` must be on the same volume, and must not
exist) and writes `DIR/prerun.log` and `DIR/status.json` (`status`, `cap_status`, `returncode`, `elapsed_s`,
`swift_rc`, `rust_rc`, `pty_refused`, case, head and zone). The log holds the sandboxed tests' stdout and stderr, all
process output because no model runs. A matching pty failure signature marks the template `pty-refused` with evidence; an
unreadable log marks it `pty-unchecked`, with evidence and both test return codes null. Otherwise `status` is the cap
status and `pty_refused` is empty. The report gives status and evidence; `--prerun-save` exits 6 for `pty-refused`,
5 for `pty-unchecked`, and 0 for other statuses. `--warm DIR` makes the same stable run root, refuses a template whose
`status.json` is missing, names another case or head, or marks it `pty-refused` or `pty-unchecked` (exit 4 before any
copy, with status, evidence and instructions to re-run `--prerun-save` with a fresh setup into a new folder), and
copies its clone and CARGO_HOME with `cp -Rpc`
(copy-on-write, modes and mtimes kept, so cargo and SwiftPM count the output fresh) into a staging folder made new
(`<run base>/.rr-restore-<random>`, mode 0700). The staging folder is in the run base, outside the run root: a prerun
process that outlived the prerun (a `setsid` escapes the time cap's process-group kill) is still sandboxed and can
still write the run root, the run temp folder and the per-user T and C folders, but not there. Restore refuses to
stage when the run base is inside the run root or the per-user T or C folder; the run temp folders
(`<run base>/rrt-*`) lie below the run base, so they cannot contain it. A staged clone or CARGO_HOME that is not a
real folder is refused before any git command (`cp -R` copies a template `clone` or `cargo-home` that is a symlink
as the link: the checks and the checkout would follow it and run on its target, and the rename would place the link
itself in the run root, pointing out of it; `_place` also refuses a source that is not a real folder). In staging,
restore runs
`git checkout HEAD -- .` in the clone (from HEAD, not the index, since the prerun could leave changes staged; through
rr/gitsafe.py, with hooks, fsmonitor, the attributes file, submodule recursion and every filter driver off, and with
`--git-dir` and `--work-tree` naming the clone, since the prerun's sandboxed tests wrote that `.git` and this git runs
unsandboxed, and with replace refs ignored; a clone whose `.git` is not a real folder, or holds a `commondir` file or
a symlink anywhere in it, is refused first) and refuses the run when the index differs from HEAD (`git diff-index
--cached`, gitlinks included), a tracked file differs from the index (`git status`, submodules ignored) or HEAD is not
the case head. Then it renames both trees into place at the same fixed run-root paths (one filesystem, so each rename
is atomic), reaching each destination folder from the run root through descriptors opened with O_NOFOLLOW, so a
symlink on the way is refused, not followed. The run root's own name is in the survivor's grant too, so restore never
resolves it: before copying, it opens the root by name relative to the resolved run base with O_NOFOLLOW (a symlink
there is refused), checks that the folder is the one `stable_root` made (device and inode taken when it was made, so a
new folder put in its place is refused), and makes every rename relative to that one open folder; a destination that is a file, a symlink or a non-empty folder is refused
(an empty folder is replaced, which loses nothing). On any refusal the
staging folder is removed; a clone already renamed into place when the CARGO_HOME rename is refused stays there. The
HEAD check and the leak
check (steps 2 and 3) run on the restored clone, and step 5's check of the cargo git caches runs on the restored
CARGO_HOME; the stray build-folder refusal is skipped, since the template's `cargo-target` is expected. The output is
reused only at the path it was built at, hence the stable root: one run of a case holds it at a time (a second gets
exit 4), and `--keep` leaves it in place, so the next run of that case is refused until it is removed. A warm run's
referenced files come with the template: the prerun's setup copied them into the clone (checked by `copy_referenced`
then), so step 8 finds them already there.

**Results are written by the parent only.** The profile has no grant on `/private/tmp/rr-results/`. The parent makes
the run's results folder new, opens `stream.jsonl` and `stderr.log` itself (O_CREAT|O_EXCL|O_NOFOLLOW, relative to a
descriptor of the folder) and hands them to the run as its stdout and stderr, then writes `command.json` and
`result.json` the same way: a name that exists, a symlink above all, is refused, never followed.

**The model call.** The run does not start claude-home: claude-home reads `~/.config/cliproxy-home`, which the run
may not read. The parent gives the claude binary the environment claude-home would: ANTHROPIC_BASE_URL (MiniLLM) and,
at a live launch only, ANTHROPIC_AUTH_TOKEN read then from `~/.config/cliproxy-home/access.json`. The setup never
writes the token: the report and `command.json` carry the environment without it. claude-home's `--settings` file
holds only those env values (and an empty ANTHROPIC_API_KEY), so it is not passed.

Every setup probes the profile with the run's environment, without a model (`reports/setup-only-cr-13.md`): reading
the answers file, writing beside it, writing elsewhere in `/private/tmp`, writing in `~/.cargo/bin`, listing
`~/.ssh`, `~/.config/gh`, `~/Library/Developer` and `~/Library/Caches`, and `curl http://127.0.0.1:4242/` must each
fail with "Operation not permitted"; reading the brief and zone.mk, `curl http://minillm.local:8317/` (no token: any
HTTP status proves the route), `cargo --version`, `rustc --version`, `swift --version` (through the swift shim),
`claude --version` and
`make zone-test-status` in the clone must succeed. A probe that reads, writes or connects where it must not aborts
the setup (exit 3); any other probe not as required aborts it (exit 4). Each probe starts in a new session with stdin
from `/dev/null`, so it has no controlling terminal: the profile allows `/dev/tty`, which would otherwise reach the
terminal the setup runs in. `/usr/bin/swift` and `/usr/bin/make` are xcrun shims; xcrun keeps its lookup cache in the
per-user T and C folders (`getconf DARWIN_USER_TEMP_DIR` and its sibling, not TMPDIR), which the run may write. Should it still print a "couldn't create cache file" line, it works on uncached and the
line says nothing about the boundary, so the probes judge the output without those lines.

**The swift shim.** SwiftPM compiles each package manifest under its own `sandbox-exec`, and sandbox-exec cannot
apply a profile inside a process that already runs under one, so inside the run's sandbox every `swift build` would
fail at the manifest. The setup writes a `swift` script to `<run root>/shim/swift` and puts `<run root>/shim` first
on the run's PATH (rr/swiftshim.py). It adds `--disable-sandbox` and `--cache-path "$HOME/swiftpm-cache"` (the
run's copy of the SwiftPM repository cache, above; `$HOME` is the run's) to `swift build`, `test`, `run` and
`package` and passes everything else (`swift --version`) to the real swift, the first `swift` on the run's PATH
(`/usr/bin/swift` when none). The run's own sandbox still bounds the build. The shim's text is round 1's byte for
byte and is in the fingerprint as a template (the real swift's path left out); its `real=` line is unquoted, so the
setup refuses a real swift whose path holds a character outside `[A-Za-z0-9/._+-]` (exit 4).

Not covered by the boundary:
- Outside the home folder and `/private/tmp`, the machine stays readable: `/private/var/folders` (every process's
  per-user temp and cache folders), `/Users/Shared`, `/Applications`, `/opt/homebrew`, `/usr/local` and system
  paths. Nothing checks that no answer is there.
- The per-user T and C folders (`/private/var/folders/<..>/T` and `/C`) are readable and writable, and the rest of
  the per-user folder readable. A run can leave files in T and C that outlast it, and a later run can read them; any
  other process of the user can too.
- The pseudo-terminal grant takes every `/dev/ttysNNN` (SBPL cannot name a device that does not exist when the
  profile is applied); the last rule denies again only the terminals that existed at setup. Two gaps follow. A
  terminal Bob opens after setup is not denied: a run can write to (and ioctl) it, typing into or reading from it
  where the terminal lets it. And a terminal listed at setup that closes before or during the run frees its number;
  the kernel gives the lowest free number to the next openpty, so the run's own pty can land on a denied number,
  and openpty then fails (reproduced by hand): the product's test watcher prints `OSError: out of pty devices`,
  raised in pty.py's `_open_terminal`. `pty.openpty` swallows `os.openpty`'s EPERM and falls back to the old
  `/dev/ptyXY` names; `os.openpty` called directly prints `PermissionError: [Errno 1] Operation not permitted`.
  The harness detects matching tracebacks in the run's tool output and marks the run `pty-refused` (exit 6), not
  scored, for a re-run with a fresh setup. A machine truly out of ptys prints the same sign. The warm pre-run's
  process log uses the same anchored classifier: a match marks the template `pty-refused` and `--warm` refuses it.
  A refusal can leave a partial build and appear as a failed `swift_rc`; restoring it could spend the warm run's
  time cap compiling and be scored as a model timeout. A matching recorded traceback also earns a mark, not a pass.
  The pre-run is marked, not retried
  in place: the profile denies the same numbers, the kernel picks the next free one, the clone and CARGO_HOME have
  already moved into the template after its tests, and an existing template folder is never overwritten.
- A case whose `Package.swift` depends on a `moot-*` URL cannot resolve offline: those repos are left out of the
  SwiftPM cache copy and the network is closed, so its swift build fails at resolution.
- Mach and XPC services stay allowed (`allow default`). A process the run asks launchd to start (`launchctl`, `open`,
  `osascript`, XPC services such as Xcode's build service) runs outside the sandbox, with Bob's full access.
- Port 8317 is open on every host, not only MiniLLM's (SBPL cannot name a host). Everything MiniLLM itself serves is
  reachable.
- A live run's environment carries the auth token (as under claude-home): the model could print it into its
  transcript.
- A warm template's `.git` was written by the prerun's sandboxed product tests and is read by the setup's unsandboxed
  git (`--warm`'s checkout and status). Every git call of the harness goes through rr/gitsafe.py, which passes
  `core.hooksPath=/dev/null`, `core.fsmonitor=false`, `core.attributesFile=/dev/null`, `submodule.recurse=false`,
  and for every filter driver named in any config scope an empty smudge, clean and process with `required=false`,
  so a planted hook, fsmonitor command or filter command does not run. `--warm`'s status passes
  `--ignore-submodules=all`, since status enters a populated submodule whatever `submodule.recurse` says and would run
  the filters of the submodule's own config; a gitlink staged in the index is caught by `diff-index --cached`, which
  reads no work tree file and enters no submodule. Restore refuses a clone whose `.git` is a symlink or a `gitdir:`
  file, holds a `commondir` file (git honours one even under `--git-dir`, reading config, refs and objects from the
  folder it names), or holds a symlink anywhere inside it (git would read, and through a lock file's rename write,
  wherever it points). It passes `--git-dir` and `--work-tree` itself, so a `core.worktree` in the template's config
  cannot move the checkout, and `--no-replace-objects`, so a `refs/replace/` entry cannot swap HEAD's content. All of
  that runs in restore's staging folder, which a surviving prerun process cannot write, so its `.git` cannot change
  between the check and the checkout. Still not covered: an `objects/info/alternates` file still lends git another
  repository's objects (read only, and found by sha, so they are the bytes the sha names; the leak check counts any
  forbidden commit they make reachable); a submodule's own files are neither reset nor checked.
- After the rename, the clone and CARGO_HOME sit in the run root, which a surviving prerun process can still write.
  run.py's later reads of the clone (step 2's `rev-parse HEAD` and `remote`, step 3's leak check) and the run itself
  see whatever such a process writes after the rename. Restore's own checks and checkout all happen in staging.
- Restore pins the run root's folder; the rest of the setup does not. A surviving prerun process can swap the run
  root's name for a symlink, and run.py's path-based steps (making `claude-config/` and `home/`, `S.contained` on the
  clone path, later reads and writes by path) would follow it. `stable_root` takes the folder's identity between its
  mkdir and an open of the new name, a window in which such a process could put its own folder there.
- `swift_rc` and `rust_rc` are recorded in `status.json` and the report, not enforced: a template whose tests failed
  is not refused for those return codes. Restore also accepts a template without pty keys, subject to its other checks.
- A prerun whose tests add a cargo git database or checkout (a git dependency fetched or checked out during the
  prerun) leaves files under the template's `git/` dated after the review start, so step 5 refuses every `--warm` run
  from that template (exit 3). It fails closed.

Not proven without a model call:
- That a whole live review fits the profile: only the probes above have run under it. Claude Code's own needs
  (ripgrep, its sockets, its non-model traffic such as update checks, which the profile refuses), a cargo build and
  test of the product from the copied registry, and a SwiftPM build with HOME moved (a write SwiftPM still makes to
  the real `~/Library` would be refused and fail the build, not leak) are untested. A refused path or connection shows
  as "Operation not permitted" in the run's transcript or stderr. One check beyond the probes, by hand on
  2026-10-30: under the built profile, `cargo run --offline` of a scratch crate with a registry dependency (itoa)
  compiled and ran from a private CARGO_HOME.
- That SwiftPM resolves third-party packages from the cache copy through the run's `.gitconfig` rewrite: that path
  has run only against a stub swift and stand-in caches.
- That claude reaches MiniLLM from inside the sandbox: curl does; claude's own name lookup and macOS's Local Network
  permission for it inside sandbox-exec are not proven.
- A test in the clone that connects to a TCP port it opened itself is refused (only unix sockets in the run folders
  connect); a product test that does this fails under the profile.

**Git.** The clone is a `git init` plus `git fetch` of exactly the reviewed head over file:// (never `--local`,
`--shared` or alternates), with FETCH_HEAD and reflogs removed and no remote, and `leak_check` fails the run if
`git rev-list --all --reflog` or `git cat-file -e` finds any `later_commits` or `fix_commit` SHA.

**Content.** Every run-root file outside the clone's checkout and the run's CARGO_HOME, and the installed `.claude/`,
is scanned for every hex token of 7 to 40 digits that is a prefix of a forbidden SHA; a hit aborts (exit 3). The
checkout itself is the reviewed head (the leak check covers it); the rest of the clone is its `.git` (the leak check
again) and any referenced file copied into it (checked below), since the setup puts no build output there; a
`--warm` run's clone also holds the template's build output, not scanned, which the head's own tests made in a fresh
clone of the head. The CARGO_HOME holds third-party sources and archives, and its git databases are checked by SHA
and by file time (above). The SwiftPM cache copies under the run's HOME are scanned with the rest: the `moot-*`
filter goes by folder name only, and no other check reads those repos. Designer-Model's run.py (round 1's copy since
04:14) skips home/swiftpm-cache in this scan; this harness scans it.

**Setup writes.** Every file the setup writes from case or checkout data (the order, the agent and its rules, skills
and test-runner, the referenced files, the brief, the prompt, the profile, the swift shim, the run's `.gitconfig`)
goes through `setup.safe_write`: created new (O_CREAT|O_EXCL|O_NOFOLLOW), lexically under the run root or the clone,
refused when any folder on the way is a symlink, and checked by `contained()`. The checkout is the reviewed head, so
it can track `.claude` or a folder in it as a symlink; the setup refuses rather than write through one.

**Referenced files.** A path in the brief or order that maps under the run root and does not exist there is copied
from its original only when the original is a regular file, last modified before the case's `review_start`, with no
forbidden SHA prefix; anything else is listed as a dangling warning with the reason.

**Moot.** No moot estate is reachable: the command uses `--strict-mcp-config` with an empty config, the estates'
folders are under the denied home folder, and the profile refuses a connection to the estate's port.

## Tests

```
/Users/bob/devlop/codeteam/bin/zone-tool test --key "one model/benchmarks" --cached --single --timeout 300 -- /opt/homebrew/bin/python3 -m pytest -q -p no:cacheprovider model/benchmarks
```

With `CODETEAM_TEST_GROUP` unset, the command runs the default unit group. To include integration cases, set
`CODETEAM_TEST_GROUP=integration` in pytest's environment; `zone-tool test-one` passes that variable through to the tests it runs.

Across both groups, the tests cover case and answer loading (including the real case files), the clone and leak check on a fixture repo,
the time cap, the fingerprint, the R5 model lines, the path rewrite, the sandbox profile (real `sandbox-exec` probes:
a TCP connect to a loopback port the test opened is refused, the allowed port connects and another is refused, a unix
socket outside the run folders is refused; reads under a stand-in home are refused but for its allowlist,
`~/.ssh`-like and `~/.config`-like stand-ins included, and the real `~/.ssh`, `~/.config/gh`, `~/Library/Developer`,
`~/Library/Caches` cannot be listed; no write grant outside the run parameters, device files, the per-user T and C
folders and the pseudo-terminal devices, read off the profile text with an s-expression reader; a write in the real
per-user T and C goes through and one in the per-user folder itself or its `0/` is refused; `xcrun --show-sdk-path`
and `swift --version` run without cache or permission errors; a stand-in `~/.cargo/bin` and the results folder are
not writable; denied trees unreadable and unwritable, run root and zone.mk readable; the terminal block: listed ttys
denied last, the `@TTYS@` template, an empty list, malformed names refused, a tty open before the profile was built
refused and a new pty allowed; `probe` starts its child as a session leader with stdin from `/dev/null`), the
run's CARGO_HOME (registry and git only, no
symlink followed) and its git cache check, containment and `safe_write`, the agent installation refusing a `.claude`
symlink, the results folder refusing a planted symlink, SHA prefixes, the tools restriction, referenced files, the
run environment, the pseudo-terminal grant (openpty under the profile), the swift shim (its text pinned to round 1's,
a stub swift for the arguments), the SwiftPM cache copy and its gitconfig on a stand-in cache (moot-*, symlinks and
plain files left out, unsafe URLs and paths refused), and run.py setup-only end to end on a fixture case with a
stand-in `--cargo-cache` and an empty stand-in `--swiftpm-cache`, never the real one (one setup that
succeeds; one with a `cargo-target` and a `DerivedData` in both the case worktree and the lane's exchange worktree,
among them the later fix's test binary `debug/deps/serde-<hash>` named like the registry crate the head's Cargo.lock
lists, after which the clone holds neither and no byte of them is in the run root; one whose order holds a 7-hex
prefix of the fix commit and aborts with exit 3; all three skip when MiniLLM itself is down, since the setup's route
probe needs it; the setup-only tests also skip up front when cargo, rustc or python3 is missing from the run's PATH,
with a reason starting `Missing tools: ...`), and warm builds on a `git init` fixture with a stub command in place of
make (restore brings the clone and CARGO_HOME back at the run's paths with the build output and its mtime kept,
worktree and index reset to HEAD and the template untouched; restore refuses a template with no `status.json` or for
another head; a stand-in for
a surviving prerun process that plants a `.git` symlink at the run-root clone between the check and the checkout
cannot steer restore's git to the decoy it names; restore refuses, copying nothing, a run base inside a
survivor-writable folder and a clone outside the run root; it leaves no staging folder after a success or a refusal;
it refuses, not follows, a symlink at a folder on the way to the clone; it refuses a run root swapped for a symlink
(with the clone given resolved, as run.py gives it, or under the root's name) and one replaced by a new folder of the
same name, placing nothing; it refuses a template whose `clone` or `cargo-home` is a symlink, leaving the folder it
names untouched; stable_root returns the made folder's identity; prerun_save
runs only the given argv, moves the trees in without `.claude`, records `swift_rc` and `rust_rc` and refuses a second
save to the same folder; the pre-run command is pinned byte for byte; the stable root is one fixed path per case,
held once, and refused under `~/devlop` before anything is made). Every test is under 5 s.

`tests/test_ptyrefused.py` covers the classifier on recorded tracebacks and stream lines, the result record and
`results.read_file`. `tests/test_warm_ptyrefused.py` covers `find_in_log` on recorded tracebacks in build output,
pre-run status for a refusal, a clean run and an unreadable log, restore's refusal of both marked statuses before
copying, and `_prerun_outcome`'s exit codes and report lines.

## Known limits

- **Results folder does not refuse a mismatched run.** The spec's rule that a results folder refuses a run whose
  fingerprint or case set differs is not built: the fingerprint is recorded in `command.json` and `result.json`, and
  nothing compares it. It is needed before a comparison round.
- **No team hooks.** The team's hooks (zone guard and the rest) are not installed in the clone; the run uses only the
  clone's project and local settings (`--setting-sources project,local`) and `--permission-mode bypassPermissions`.
  A production change-reviewer runs under them.
- **No user CLAUDE.md.** The run's CLAUDE_CONFIG_DIR is a fresh folder in the run root, so `~/.claude/CLAUDE.md` does
  not load (a production reviewer may load it).
- **LFS files stay pointers.** The harness's git (rr/gitsafe.py) turns every filter driver off, so an LFS-tracked
  file is its pointer text.
- **Terminals.** The profile denies the terminals that existed at setup, not ones opened later; and a listed terminal
  that closes frees its number for the run's own openpty, which then fails with EPERM ("Not covered" above). The
  watcher prints `OSError: out of pty devices`; direct `os.openpty` prints `PermissionError: [Errno 1] Operation not
  permitted`. The harness marks a matching traceback in tool output `pty-refused` (exit 6), not scored, for a re-run
  with a fresh setup. A machine truly out of ptys prints the same sign. A matching warm pre-run log marks the template
  `pty-refused` (exit 6); `--warm` refuses it, and a fresh setup and new template folder are needed.
- **Unreachable heads are lost at gc.** A case whose `head_reachable` is false exists only as an unreferenced object
  in `/Users/bob/devlop/.repos/mootx01-ee.git`; the source repo's next gc can remove it. Run such a case (or preserve
  the object) before then.
- **Not the team's build environment.** The run's environment is KEEP_ENV, the run's own HOME, CARGO_HOME and temp
  folders, RUSTUP_HOME, CARGO_NET_OFFLINE, ANTHROPIC_BASE_URL and the zone variables (rr/setup.py `run_env`); it does
  not carry team-moot's `MOOT_SWIFT_XCODE=1`, `ZONE_TEST_FLAGS`, `RUSTC_WRAPPER` (sccache) or `SCCACHE_CACHE_SIZE`
  (codeteam `teams/moot.toml`), and the run's CARGO_HOME has no `config.toml` (Bob's names codeteam's sccache wrapper,
  which the run cannot read). So the product's `scripts/moot-test` runs `swift test`, which builds into the package's
  `.build` from nothing, where a team session would build through xcodebuild and Xcode's compile cache; and Rust
  compiles every crate, third-party ones included, without sccache.
- **A run compiles cold, inside its time cap, unless it is warm.** A `--warm` run starts from its case's template
  ("Warm builds" above) and compiles only what the head's tests did not build; the rest of this item is about a cold
  run. No build output is copied in (see "No build output" above), so the
  first `make zone-test` or `cargo test` the reviewer runs compiles what it needs from nothing, and that time counts
  against the cap (default 3600 s); later builds in the same run reuse the run's own output. Not measured for this
  harness (it would mean building the product). The team's records give the scale of a cold build in a team
  worktree: 169.87 s for a filtered Swift test (product doc `docs/status/CODEX_ESTATE_ACCESSOR_LOCKDOWN_REPORT.md`),
  1m51s for a Rust test build at load about 60 (team-moot `workcrews/tooling/ledger/orders/test-profile-opt-level.md`),
  and more than 10 minutes for GeniusLocusKit's Rust port (team-moot
  `workcrews/GeniusLocusKit/ledger/orders/install-key-custody-c.md`). Every model in a comparison pays this cost on
  the same case, so it narrows the cap rather than favouring one model; a cold build long enough to reach the cap
  ends the run as a timeout, which does not count.
- **Dangling paths.** Paths in a brief that point at files the checks refuse (modified after the review started, not a
  regular file, holding a forbidden SHA prefix, or gone) do not exist in the run root; each setup lists them as
  warnings with the reason.
- **YAML through Ruby.** Homebrew python has no PyYAML; the agent frontmatter is parsed and written with the system
  Ruby's Psych (`/usr/bin/ruby`). The built frontmatter is re-parsed and checked equal to the source with only
  `model:`, `effort:` and `tools` changed.
