# SPEC: branch flow v5 (2026-11-06). Approved with amendments A1-A6; phase 1 in build

**As built: see `SPEC-branch-flow-v5.1.md` (2026-11-08).** This text is the approved 11-06 design; v5.1 records what the code does now.

Supersedes v3 and v4.

Two rules.
**A zone never receives work that has not landed.** The only way work reaches another zone is through integration.
**Nothing counts as tested unless the landing tool tested it.** A lead's own test runs are for the lead. The gate ignores them.

## 1. Why

In v2 a lead tests its own zone, in its own tree, and pushes to exchange. Every zone pulls exchange. Nobody checks
whether the change breaks the other zones. A single filtered test is enough to satisfy the push check, and
`--untested` skips it. In three days: 7,258 single-test runs, 42 full-suite runs, 104 pushes to exchange. Broken
functions reach every zone.

## 2. Trees

```
main
 └── integration                 changes only by a landing; always type-checks whole
      ├── work order tree         one per work order; cut from integration's tip
      ├── landing tree            one per repo, long-lived; checked out to integration's tip for each landing
      ├── arbitration tree        (phase 2) integration + one interface change; lives until its group lands
      │    └── fix tree           (phase 2) one per affected zone; cut from the arbitration tree
      └── (alphallm)              a clone that runs the full suite on integration's tip
```

| Tree | Lives | Cut from | Who edits |
|---|---|---|---|
| integration | always | main | the landing tool only; one squashed commit per work order |
| work order tree | one work order | integration's tip | the lead |
| landing tree | always, one per repo | checked out, not cut, under the lock | the tool; nobody else |
| arbitration tree (phase 2) | one interface change | integration's tip plus the change | the tool merges fix trees in |
| fix tree (phase 2) | one zone's fix for one interface change | the arbitration tree | the affected zone's lead |

Exchange is gone. Standing zone worktrees are gone. The warm build cache is cloned (`cp -c`, instant) from the
landing tree into every new tree.

## 3. Life of a work order

| # | Step | Who |
|---|---|---|
| 1 | Work order arrives; a tree is cut from integration's tip | tool |
| 2 | The lead does the work. It tests as it likes. Those runs are for the lead | lead |
| 3 | The lead queues it. The tool merges integration into the tree first. A conflict goes back to the lead now | lead, tool |
| 4 | At queue time: the tool records the reach (files, packages, zones). **A1:** CodeGraph compares old and new declarations; a changed declaration with callers outside the zone marks the work order **interface** and the affected zones get one notice. A body-only change gets no notice and no hold: the gate still runs its reached tests. Kong starts reviewing | tool, Kong |
| 5 | Its turn: the landing tree is checked out to integration's tip and the batch (§5) is merged in, one squash per work order, in queue order | tool |
| 6 | The gate runs (§4) once on the batch | tool |
| 7 | Kong's verdict is read. If integration (or an earlier entry of the batch) moved on files this change touches since the review, Kong re-reviews; otherwise the earlier verdict stands | tool, Kong |
| 8 | Pass: each work order's squashed commit goes onto integration in order. Message carries the work order id and its commit log. Hash goes to `landed.log`. History kept under `refs/landed/<wo>` | tool |
| 9 | The work order tree is deleted. alphallm is told the new hash (§7) | tool |
| 10 | Every open tree in a zone the change reached is told: landed, pull when ready | tool |

Pulling is `wo-pull`: a merge of integration into the work order tree. Never a rebase.

## 4. The gate

Runs in the landing tree, on the merged batch, every landing. Nothing else is evidence.

| Check | What | Always |
|---|---|---|
| type check (A5) | the whole repo. Rust: `cargo check --workspace --all-targets`. Python: the syntax check, or pyright when installed. Swift: an incremental build of the warm landing tree. A repo's own `make check` replaces these | yes |
| reached tests | the tests of every zone whose package reach closure contains a changed file (callers of callers included) | yes |
| fallback | a changed file no zone's closure contains (new top-level file, script, config) reaches no zone, except a `Cargo.lock`, which runs the zones holding the crates it changes (D486). It no longer runs every zone (Bob, 2026-11-21, D615, creator #8297) | when needed |
| contract files | the zone map lists schemas, formats, config keys and wire protocols per zone, with their consumers. A diff touching one runs every consumer's tests | when touched |
| repo gate | the repo's own `make check-gates`, as today | yes |

No `--untested`. A lead's records are not read.

**Reach closure, phase 1.** A zone's closure is its folders plus every package they depend on by path, followed
through (Cargo `path =`, `[patch]` paths, Package.swift `path:`), plus `scripts/`. That over-covers wherever such a
dependency exists. A dependency the manifests don't show (a Swift package referenced by URL to the same repo) is
missed until CodeGraph's closure replaces this, and alphallm's full suite catches what it misses.

**A4, records.** A record answers only when it was made in the landing tree and nothing in its package's reach
closure changed since, the closure taken from CodeGraph. Until that closure check is built, no record answers:
every reached test runs (phase 1).

The gate's test jobs run in the build queue's first class (`full` today; a `land` class with a guaranteed share
replaces it). Leads' own runs wait behind it.

## 5. The landing queue

| Rule | |
|---|---|
| one queue per repo | a directory, one file per entry, `<timestamp>-<wo>` |
| serial | one batch holds the lock from step 5 to step 9; integration cannot move under a check |
| **batch (A3)** | every waiting entry whose review is in is stacked (up to `batch_max`) and gated once. One full-sized gate covers the whole batch: that is what makes a PersistenceKit change affordable |
| bisect | a failed batch is bisected on its cumulative commits to the first entry that fails; that entry is bounced, the rest are gated again (as built at 929dd2c (D553-D565): no bisect and no rerun; the failing tests' frames are matched against each entry's diff, matched entries go back, the rest land, and a failing step that matches no entry becomes a fix finding for its zone) |
| no parallel gates | not now: each needs its own landing tree (a 35 GB cache) and they split the CPU budget, they don't add to it |
| order | by filename; orchestrator `land-next` moves one to the front, `land-hold` parks one |
| bounce | a failed work order leaves the queue with its record; when its lead queues it again it goes to the back |
| `--with` (A6) | `land <wo> --with <wo2>...` queues a set that lands together or not at all: one unit in batching and bisect (as built at 929dd2c (D553-D565): one entry in a batch; there is no bisect) |
| Kong late | past 30 min the orchestrator and Bob are told; the queue moves to the next entry whose review is in |
| Kong down | `land-one --skip-review`, orchestrator's identity only; the gate still runs; the log says so |

## 6. Interface changes

**Phase 1 (A6).** An interface work order that fails the gate in another zone is bounced to its lead with the
failing call sites. The lead cannot fix another zone's files, so the orchestrator opens a fix work order in each
affected zone by hand and the set is queued with `land --with`.

**Phase 2: arbitration.** As written in v5 §6: holds on affected zones, an arbitration tree, fix work orders opened
by the tool with call sites, fix trees cut from the arbitration tree, the group landed as one commit naming every work
order, withdraw, timeout, and missed dependencies filing a fact. Built after phase 1 has run on moot for a few days.

## 7. Integration validation on alphallm

Unchanged from v5 §7: after each landing the main Mac sends the hash to alphallm and doesn't wait. alphallm runs the
full suite with toolchain parity checked and appends to `results.jsonl`. A watcher marks green hashes promotable, or
bisects red ones and reverts the culprit as a landing. `promote` takes only a green hash.

## 8. Disk

Unchanged from v5 §8.

## 9. Who does what

Unchanged from v5 §9, with one correction (A2). **Enforced:** a `reference-transaction` hook rejects any update of
`refs/heads/integration` that brings a commit without the trailer `Landed-By: codeteam land-one`. It fires for every
ref update in all 187 worktrees, so it returns at once for anything that is not `refs/heads/integration`.
(`pre-receive` never fires in a local repo.)

## 10. Scripts

State is git refs, the queue directory, `landed.log` and `results.jsonl`. No database. Phase 1 is one program,
`codeteam-land`, whose subcommands are the v5 scripts (Python: batching, bisect and locking are fragile in shell).

| Phase 1 | `wo-cut`, `wo-pull`, `land [--with]`, `verdict` (Kong's answer), `queue-run [--once]`, `land-one [--skip-review]`, `land-hold`, `land-next`, `queue`, `revert`, `install-hook`, `test-flow` |
| Phase 1, second step | `integration-check` and `results-watch` (alphallm), `promote` on green, the CodeGraph interface notice (A1), the record closure check (A4), the `land` build class, `zone-clean-idle`, `migrate` |
| Phase 2 | `arbitrate open/merge/land/withdraw`, holds |

Removed when the team moves over: `push-up`, `pull-down`, `integrate`, `ready`, `--untested`, the exchange worktree,
the standing lane worktrees, the feature state machine in `team.json`.

## 11. Moving from v2

Unchanged from v5 §11.

## 12. Tests

As v5 §12, plus: a batch of three gates once; a batch with a broken middle entry bisects to it and lands the other
two in order; `--with` lands both or neither. Arbitration cases wait for phase 2.
As built at 929dd2c (D553-D565): a failed batch is not bisected; the entry its failing tests' frames match goes back
and the other two land.

## 13. Decisions taken (flip any)

| Decision | Alternative not taken |
|---|---|
| a lead's test records are not evidence | `covered` stays a gate |
| interface = changed declaration with outside callers (A1) | any changed symbol with outside callers |
| batch the waiting entries, bisect on failure (A3) (as built at 929dd2c (D553-D565): batched, no bisect; the culprit comes from the record) | serial one by one; parallel gates |
| landing-tree records answer only with an unchanged CodeGraph closure; none until built (A4) | zone-tool's manifest scope |
| phase 1 pairs interface fixes by hand with `land --with` (A6) | arbitration in phase 1 |
| bounced work goes to the back | keeps its slot |
| one long-lived landing tree per repo | a fresh tree per landing |
| full suite on alphallm after landing, not in the gate | full suite in every landing |
| exchange's tip becomes integration in one step | landing exchange's squashes one by one |
| one Python program for the scripts | shell scripts |
