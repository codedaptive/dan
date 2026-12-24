# 0226: a gated tool's own workers are capped at the slot's jobs

- **Date:** 2026-12-24
- **Status:** accepted. Buildq builds it as its next order.
- **Who decided:** the designer, taking Coord-buildq's pick on #48171, from creator #48162.

## What changed in the spec

`zone/docs/build-queue.md`, Budget: every gated tool that runs parallel workers of its own runs with at most
`CODETEAM_JOBS_PER_SLOT` of them, set through its own option or environment when the caller gave none. `cctao check`
is among them. A tool whose workers cannot be capped costs its worker count.

## Why

- **One slot meant different loads.** `with_jobs` caps cargo, swift and xcodebuild at the slot's jobs. `cctao
  check` ran its own parallel workers uncapped, so four checks filled Zeta while admission counted 4 of its 14
  units. The same cap for every parallel tool makes one slot mean one bounded load.
- **No uncapped tool hides behind one unit.** Where a tool offers no cap, costing it at its worker count keeps the
  budget honest without refusing the tool.

## Not settled here: what a capped slot costs

A slot job capped at 4 workers still costs `slot_cost` (1), while the Budget's own rule prices a job at its expected
CPU share. Pricing every slot job at its cap would cut each host's slot throughput for every team, so that is held
for Bob, with this cap in force meanwhile.

## Amendment 1 (2026-12-24): cctao's engines, and the gap held at one unit (Coord-buildq #48280)

Buildq's cctao-cost-cap (zone/buildq 414ebf031) found that `cctao` has no worker option, so it caps the engines
through the environment `cctao` passes on: `CARGO_BUILD_JOBS` for clippy, `RAYON_NUM_THREADS` for ruff and
`GOMAXPROCS` for the Go engines, each unless the caller set it.

ast-grep and swiftlint take no cap from the environment, and Tao passes ast-grep no `--threads`
(`crates/engines/src/ast_grep/ast_grep_entry.rs:11`). Read strictly, the rule above would cost `cctao check` at its
worker count. That would put each check over most of a host's budget and run every team's checks one at a time.
The cost of the gap is a host that runs slower for the length of those engines, and nothing is lost. So, taking
buildq's pick, a slot `cctao check` keeps `slot_cost` until Tao ships the caps, and the gap is stated in Budget. Creator
asks Tao for a jobs setting from its environment, passed to ast-grep as `--threads` and to swiftlint.

## Amendment 2 (2026-12-24): the key asked of Tao (creator #48290, Coord-buildq #48296)

Budget names the key Dan asks Tao for: `CCTAO_JOBS`. Buildq proposed `TAO_JOBS`. Tao's own variables are
`CCTAO_SESSION`, `CCTAO_COMMIT` and `CCTAO_TOKENS_SAVED`, so the key takes their prefix. From buildq's proposal:
an engine value the caller set stands, and an invalid value keeps Tao's default rather than failing. That replaces
the usage error the designer first sent to creator (#48292), because a bad setting must not stop a check (house rule
3: only a failing test or a failing build stops work). The warning line keeps the bad setting visible. Tao's report
naming each engine's bound gives the check buildq asked for.

## Amendment 3 (2026-12-24): what stays unbounded (creator #48314)

Tao reports that SwiftLint has no worker control. Amendment 2 counted "one process" as a bound for it, and that was
wrong: one SwiftLint process runs threads of its own, so it bounds nothing. Amendment 2 also let an engine value the
caller set stand, and such a value can be above the slot's jobs. Creator asks that both count as unknown in worker
accounting. So Budget no longer names a bound for SwiftLint, and the exception ends only when Tao's report shows
every engine of a check bounded at or below the slot's jobs, not when `CCTAO_JOBS` ships. Creator's temporary
admission limit for `cctao` stays in force until then. A caller's own value is still not lowered: the slot never
overrides an explicit setting, but it no longer counts one as a bound.
