# Claude hook migration checks

Baseline `2c57c60e3`, worktree `dan-w5`. The before tree came from a Git archive of the baseline. Both sides used Homebrew Python 3.15.

## Active Bash PreToolUse imports

These are the second-pass measurements for a running lane. Each cell is the median of ten fresh
`/opt/homebrew/bin/python3.15 -X importtime` processes after a warm-up for each side. The trials
alternated which side went first. Both trees used precompiled bytecode in a private cache.
Each observation sums the numeric **self** column in microseconds. It measures imports only.
It excludes the rest of startup, Git execution and decision time.

| Entry and Bash decision | Before (µs) | After (µs) |
| --- | ---: | ---: |
| zone-guard.py (allow) | 124,103.5 | 72,704.5 |
| zone-guard.py (refuse) | 134,611.0 | 88,033.0 |
| harness-guard.py (allow) | 52,496.5 | 44,130.0 |
| harness-guard.py (refuse) | 50,362.0 | 45,193.0 |

Both entries received a `PreToolUse` event with `tool_name=Bash`, a tool-use ID and a real
temporary Git working directory. The temporary team had a manifest, team.json, a tracked
`other/file`, `CODETEAM_SESSION=zone`, `CODETEAM_ZONE=zone` and `CODETEAM_SWT` set to the checkout.
Zone ran with `pretool`. Both guards allowed `git status --short`. Zone refused
`printf x > other/file` with exit 2 and an outside-zone diagnostic. Harness denied a
`printf x` redirect to the temporary home's absolute `.claude/settings.json` path in its JSON
response. The harness received a product manifest named `x.toml`. The trials checked decisions
and the absence of logged fail-open errors. The hook judged each command without executing it.

## First-pass startup measurements

The earlier 261 ms to 11 ms zone result is the **no-session early exit**. It does not measure
an active Bash call. The Read cases below exercise an active session without Bash parsing.

Each cell is the median of ten fresh processes after one warm-up. The trials alternated which version went first. The unit is microseconds, summing the numeric **self** column of `python3.15 -X importtime` once per process. Counting cumulative rows would count nested imports repeatedly. These measurements exclude time in Git, Wuji, shell commands and the hook's decisions. Machine load varied across entries, so compare within a row.

The ordinary input was `{}` with a temporary home and working directory, an empty `CODETEAM_MANIFEST`, and no inherited session. Zone ran with `pretool`. Worktree creation exited 1 for a missing name. The snapshot child received `/usr/bin/true` in place of Wuji. Metrics used the exact embedded Python command and flags, with its stderr redirection removed to collect the profile. The push gate used `PYTHONPROFILEIMPORTTIME=1` and its passthrough audit record was checked. It starts no Python on that path. A matched push, a populated worktree creation and snapshot failure handling are outside these startup measurements.

| Entry | Before (µs) | After (µs) |
| --- | ---: | ---: |
| agent-effort-guard.py | 25,428.0 | 21,337.5 |
| capture-metrics.sh | 19,672.0 | 19,397.0 |
| ccwuji-snapshot-run.py | 46,569.0 | 39,148.0 |
| effort-mode.py | 36,607.0 | 28,568.0 |
| gate-push.sh | 0.0 | 0.0 |
| harness-guard.py (no manifest) | 73,506.5 | 8,592.0 |
| provenance.py | 60,470.5 | 39,055.0 |
| review-record.py | 36,609.5 | 32,308.0 |
| shell-loop-guard.py | 24,683.0 | 20,916.5 |
| worktree-create.py | 25,567.0 | 22,303.0 |
| worktree-remove.py | 53,725.0 | 40,092.0 |
| zone-guard.py (no session) | 260,980.5 | 10,868.5 |
| harness-guard.py (active Read) | 61,686.0 | 37,466.5 |
| zone-guard.py (active Read) | 149,485.5 | 31,092.0 |

The two active Read rows used a temporary team manifest, session and zone named `zone`, a worktree path and a Read event. All other timing rows use the ordinary input described above.

The initial paired measurements flagged metrics and snapshot. The table uses new paired trials for those two after the code changed. Snapshot defers failure-only imports. Metrics runs with isolated, site-free Python and lazy imports, writes ASCII-safe JSON bytes under the existing lock and formats the supplied nanoseconds at microsecond precision. Its small median difference is within ordinary timing noise.

## Second-pass verification

- The 17 JSON tables ran twice, once through the fake ports and once through the real zone entry. All 327 rows passed each time, including every exit-2 refusal, Stop decision, brief and context state check.
- The hook selection passed 2,594 cases across the unit and integration groups. The program suite passed the existing 131 cases and 11 new cases. The latter run both worktree entries, the metrics command and the push gate with `/usr/bin` first, exercise the gate with its Python package missing, and check a failed zone recorder import.
- Validation also checked the detached worker and compared the hook and shared owners in the checked-in team manifest with the guard's wall rule. Another 27 CLI wall, manifest and bundle cases passed.
- The Files, Git, Clock, Proc, Wuji and Jin contracts and the layer suite passed 215 cases. The sandbox denied `ps` for one descendant check. The layer allowlist is unchanged.
- The CLI fixture in `tests/run.sh` replayed all 56 runtime rows with zero wall-table misses. The manifest audit found one owner for each of 441 hook paths and no disagreement with the hooks or shared lane walls. Across the repository, 194 pre-existing paths still have no owner and none have two.

## First-pass evidence

- The hook selection collected 2,243 pytest cases before migration. The migrated selection passed 2,590 cases, including 327 recorded events, 8 worktree cases, 4 push decisions, 5 snapshot child cases and 3 metrics and effort cases. A separate validation test exercised the detached warm worker, real kernel lock, holder record, final log and release in a disposable repository.
- The baseline had 17 `zone/tests/zone-guard-*.sh` files including the setup helper. The 16 suites and the additional runtime shell suite contributed 335 shell assertions. Their 327 invocations are grouped under `zone/tests/hook_cases`. Each row pins exit status, stdout and stderr, including 147 exit-2 refusals. Paths and the displayed clock are normalized. The context rows also check the full state record. The legacy CLI comparison replays the runtime table against its own walls table.
- All 131 unchanged `tests/program` cases passed. The real snapshot check uses an isolated repository and a zero free-space floor in this sandbox. The warm validation observes the real make launch with a Python audit hook because the sandbox denies process enumeration.
- Files, Git, Clock, Proc, Wuji and Jin contracts plus layer checks passed 215 cases. The process descendant test skipped at the existing sandbox check for unavailable `ps`. The 48 Files and 67 layer checks passed again after the final path and logging changes. No allowlist changes.
- Jin 2.0.3 reported a longest path of **at least 14 links** on both sides. For example, the old `test_pretool_lane_write_words[r1fs-lane-substitution-write]` reached 220 local modules and ended at `zone_guard/shell_rewrites.py`. The new `test_pretool_ccwuji_verbs[ccwuji-own-ccwuji status-0]` reached 237 and ended at `hooks/words/shell_value.py`. Jin collapsed recursive imports into cycles, so the counts are lower bounds.
- This depth comparison sampled one case per collected module in isolated copies with a temporary Jin 2 pytest runner. Dan's own configuration uses Jin 1 checks. The new sample completed 70 cases. The old sample completed 62, including the rerun with the missing buildq fixture. Jin could not trace the original home-neutral launch through the sandbox. The samples do not establish an exhaustive maximum over every parameter combination.

## Callers that load code by name or path

- The exec-loaded `bin/land_v55/core/queue/outside_walls.py` and the session loader's `bin/land_v55/session/unowned_packages.py` import the package marker rule from `dan.hooks.zone_guard.code_package_folder`. The latter also imports `PACKAGE_MARKERS` there.
- The CLI's `share/lane_walls.py` and `share/lane_own_owns.py` bind legacy readers to `dan.hooks.zone_guard.ownership`. The ownership rule is in `dan.paths.walls`. The CLI receipt reader supplies its own callbacks to `dan.jin.crossing.passing`.
- The program obtains `zone_tool.record_review` from the checkout's zone directory on demand. The starting tree has no `dan.zone`. Review tests exercise its record construction with fake storage, locking and time.
- The detached snapshot runner retains its entry path. The warm worker now runs `lib/dan/program/warm.py` with the inherited descriptor. The shell comparison in `tests/run.sh` loads the packaged guard with the CLI fixture's ownership table.

## Ting inventory

The numbers are zero-based positions in `refactor-candidates-dan-2026-12-13.json`. The dispositions below come from source inspection. Ting cannot run in this sandbox.

| Row | Disposition |
| ---: | --- |
| 8 | Moved bake-off policy into agent effort and shared command parsing into words. No guard imports the old script directory. |
| 20 | Effort mode reads ladders, transcripts and state and publishes state through Files. |
| 21 | The seat-mark reader moved beside agent effort and uses Files. The 12-12 hotfix returns before reading the mark. |
| 24 | Root file, Git, process and clock operations use injected services. The push entry retains the raw shell audit and passthrough, and falls back to shell judgment and audit if Python fails. |
| 25 | Harness manifests and Git directory discovery use Files. |
| 26 | Provenance uses Git and Files for checkout identity, transcripts and records. |
| 27 | Zone paths, Git reads, logging, deadlines, process launches and receipt checks use the injected ports. |
| 45 | Removed four local Git runners from documentation, generated-write and shell-write tests. The request fixture uses FakeGit. |
| 74 | Removed both pinned Git launcher copies. The remote and wrapper tables supply fake configuration. |
| 75 | Combined the shell keyword and substitution tables in the keyword suite and removed the second runner. |

## Active Bash trials (µs)

```text
zone-guard.py (allow)
  before  189878 141416 149033 110856 107323 106241 116193 133245 132014 114091
  after   94382 115309 71839 74527 59265 58251 61929 73530 71879 90233
zone-guard.py (refuse)
  before  110956 150768 144824 110474 107313 124398 110250 259607 210011 157540
  after   118363 76862 81497 83686 76761 92380 75543 94092 130976 106383
harness-guard.py (allow)
  before  50145 64476 52612 47195 44935 46658 52381 70329 66492 55322
  after   47816 42516 42642 42900 55157 42619 42788 50702 45360 50220
harness-guard.py (refuse)
  before  50918 48895 46105 52035 48135 58099 53629 49806 59104 48298
  after   44172 42055 45762 43452 68191 43904 50275 47782 45741 44645
```

## First-pass trials (µs)

```text
agent-effort-guard.py
  before  25078 68771 23067 55448 25802 41138 23332 25778 22365 23267
  after   21170 20558 23258 19903 25091 22032 24167 19852 21505 16501
capture-metrics.sh
  before  35241 18086 18558 15525 16688 15177 21096 20786 22625 20963
  after   14727 16380 15056 17141 18387 21653 26271 22181 20407 34838
ccwuji-snapshot-run.py
  before  46809 43207 40421 41868 38857 90240 51138 51872 98128 46329
  after   41845 37724 33738 37853 35376 51819 40443 71482 60070 37134
effort-mode.py
  before  37846 38720 25138 37794 32376 39520 25046 35420 35350 44889
  after   26099 39466 22023 27208 26435 64535 29928 26170 34370 93864
gate-push.sh
  before  0 0 0 0 0 0 0 0 0 0
  after   0 0 0 0 0 0 0 0 0 0
harness-guard.py
  before  73920 87704 88927 73515 73498 63178 65547 64413 70698 94882
  after   23222 8737 8972 8080 8447 7577 7661 17612 9846 8227
provenance.py
  before  35275 83123 52206 64591 56350 49167 91013 290437 77695 40124
  after   28593 34657 93555 42950 124094 52887 24705 175274 28717 35160
review-record.py
  before  41573 44392 38576 48482 30051 33595 31589 37218 34389 36001
  after   30266 31822 31650 34643 28566 35757 32794 41699 31756 33370
shell-loop-guard.py
  before  27644 29631 31526 26124 31829 23242 20601 22058 19630 18393
  after   22635 31779 31042 20012 19789 21821 59139 17110 16026 15483
worktree-create.py
  before  24493 26204 21547 24930 22333 24318 46537 48738 112662 61576
  after   23614 20992 19679 26051 19532 20721 20175 41848 67787 34623
worktree-remove.py
  before  41826 164155 52270 55180 102910 203953 45192 66434 38779 51922
  after   34665 105475 37613 37331 72335 163574 53367 39655 38231 40529
zone-guard.py
  before  343943 499503 283873 221212 226018 238088 330825 340000 184882 170483
  after   9209 43088 12206 12860 15846 11610 10127 7680 7498 8081
harness-guard.py (active Read)
  before  55915 57931 58384 60123 77717 56820 73615 64922 63249 184220
  after   35927 36719 40923 38808 33992 35490 31194 44951 40552 38214
zone-guard.py (active Read)
  before  1636427 184293 174590 215776 136415 147182 140450 151789 119023 116081
  after   249686 40861 40111 31620 34891 30564 27906 27498 27458 24914
```
