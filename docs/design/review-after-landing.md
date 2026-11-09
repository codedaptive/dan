# Review after landing: the interface (codeteam v5)

Bob, 2026-11-09 (the brief "review after merge", approved with five conditions). For Designer-Model's role texts and
for every v5 team. `M` below is the team's manifest, e.g. `~/devlop/codeteam/teams/moot.toml`; the tool is
`codeteam-land`. Decisions D272 (codeteam v2/DECISIONS.md).

## 1. What changes

A work order lands when the gate passes: the type check, the tests of every zone it reaches, and the repo's gates.
No per-work-order Kong verdict is needed. Kong, Perkins and Nagatha review each **feature** once, after it lands. What
they find comes back as fix-forward work orders through the orchestrator to the zone's coordinator.

**Still reviewed before landing** (`land` prints the reason; the queue waits as it does today):

| Reason | Who must answer |
|---|---|
| Public interface: a changed declaration other zones call, or public API removed or changed | Kong |
| Contract file (`[land.contracts]`) | Kong |
| Data format or migration path | Kong |
| Security path | Kong **and** Perkins (where the team has Perkins) |
| The interface or API check could not run (no CodeGraph index, a timeout, no answer) | Kong |

A work order that changes only documents (`.md`) never waits. Path matches are case-insensitive globs on changed
non-document files. Defaults (a team adds its own in `[land.review_after] security` / `formats`):
security `*crypt*`, `*keychain*`, `*/auth/*`, `*secret*`, `*sandbox*`, `*permission*`, `*credential*`,
`*entitlements*`, `*/security/*`, `*codesign*`; formats `*migration*`, `*migrate*`, `*schema*`, `*.sql`, `*.proto`,
`*/wire/*`, `*fileformat*`, `*/formats/*`.

Work orders queued before this went live keep needing Kong's verdict (forward only).

## 2. Features (coordinators)

| Step | Command |
|---|---|
| Tag a work order with its feature (any time before it lands) | `codeteam-land M wo-tag <wo> --feature <name>` |
| Or tag it as you queue it | `codeteam-land M land <wo> --feature <name>` |
| Say the feature has no more work orders | `codeteam-land M feature-done <name>` |
| Queue a fix-forward | `codeteam-land M land <wo> --fixes <finding-id>` (or `wo-tag <wo> --fixes <id>`; repeatable) |

A feature name is letters, digits, `.`, `_`, `-`. **A work order with no tag is a feature of one**: it is reviewed as
soon as it lands. A tagged feature is reviewed when none of its work orders is open and either `feature-done` was
said or its last landing is 4 hours old (`feature_wait_hours`). A work order tagged after its feature was reviewed
starts the next round.

## 3. What an owner is told (Kong, Perkins, Nagatha)

One `REQUEST` per owner per landing batch, from `codeteam`, beginning `Review after landing (N features): `, then for
each feature: `feature <name> round <n>: <wo> (zone <zone>, <hash>, reviewed before landing|landed on the gate); ...;
findings file <path>`, then the commands below. Diff of one work order: `git -C <repo> show <hash>`. Nagatha's also
names the layer check and the full-suite results file; Kong's asks for the changelog line (section 6).

Owners: Kong always; Perkins and Nagatha where the team has them as assistants. Today: moot has both; forge and
fulcrum have Nagatha; aimodel, bench, codegraph, codeteam and tessera have Kong only.

## 4. Findings

**File:** `<team root>/land/findings/<feature>.json`, a JSON list, one entry per finding. Read it before filing. Write
it only through the commands.

```json
{"id": "feat-x#1", "time": "2026-11-09T10:36:20-06:00", "by": "Kong", "also": ["Perkins"],
 "feature": "feat-x", "wos": ["agent-a1", "agent-a2"], "zone": "SynapseKit",
 "where": "packages/kits/SynapseKit/Sources/SynapseKit/VectorStore.swift:4618",
 "severity": 2, "kind": "boundary", "what": "…", "belongs": "packages/libs/EngramLib",
 "state": "open", "fixed_by": null, "closed": null, "reason": null}
```

`kind`: `spec`, `architecture`, `boundary`, `layer`, `security`, `test`, `comment`, `other`. `severity`: 1 (high) to 3.
`state`: `open`, then `closed` (its fix-forward landed; `fixed_by` names it) or `dropped` (not real; `reason`).

| Step | Command (run with `CODETEAM_SESSION` set to your name) |
|---|---|
| File a finding | `codeteam-land M finding <feature> --wo <wo> [--wo <wo2> …] --zone <zone> --where <file:line> --severity 1\|2\|3 --kind <kind> --what "<text>" [--belongs "<where it belongs>"]` |
| Agree with an existing one (no new request) | `codeteam-land M finding <feature> --same-as <id>` |
| List | `codeteam-land M findings [<feature>] [--open] [--zone <zone>] [--json]` |
| Not real (orchestrator) | `codeteam-land M finding-drop <id> --reason "<why>"` |
| Finished reviewing a feature's latest round | `codeteam-land M reviewed <feature>` |

**Every finding names its work orders** (Bob's condition 1): `--wo` is required, and each must be a landed work order
of that feature. `finding` prints the id.

## 5. The fix-forward REQUEST

A new finding sends one `REQUEST` from `codeteam` to the orchestrator, exactly:

```
FIX-FORWARD <id> | zone <zone> | work orders <wo>, <wo2> | sev <n> <kind> | <where>: <what> | belongs: <belongs> | from <owner>. Route to Coord-<zone> as a work order; it lands with codeteam-land M land <wo> --fixes <id>. Not real: codeteam-land M finding-drop <id> --reason <why>.
```

(`| belongs: …` is left out when not given.) The orchestrator sends it to `Coord-<zone>`, never to a lead. The
coordinator dispatches it as any work order and queues it with `--fixes <id>`; its landing closes the finding.

## 6. The changelog line (Bob's condition 4)

A work order that lands on the gate gets its commit title as its changelog entry in the docs pass. Kong writes its line
as today, in `<Kong's ledger>/changelog/<wo>.md`, before running `reviewed`. `reviewed <feature>` by Kong then adds
that line under the title entry in every changelog the docs pass wrote, as one docs work order
(`docs-kong-<feature>-<round>`). Work orders Kong reviewed before landing keep Kong's line from the start.

## 7. The layer check (Nagatha)

`codeteam-land M layers [--ref <ref>] [--feature <feature>] [--json]`, at integration by default; `--feature` lists
only the violations the feature's latest round introduced (present now, absent before its first landing). The layers, lowest first, are the
manifest's `[layers] order`; moot's is `packages/libs < packages/kits < packages/apple < apps`. It reads path
dependencies in every Package.swift (`.package(path: "…")`) and Cargo.toml (`path = "…"`) and prints each one that
points to a higher layer:

```
LAYER packages/libs/ObserverSink (packages/libs) depends on packages/kits/PersistenceKit (packages/kits): packages/libs/ObserverSink/Package.swift:54
layers: 2 violations at integration (order: packages/libs < packages/kits < packages/apple < apps)
```

Exit 1 when there are any, 0 when none, 0 with a note for a team with no `[layers]`. `--json`:
`{"ref", "order", "violations": [{"from", "from_layer", "to", "to_layer", "manifest"}]}`. Each violation is filed as a
finding of kind `layer`. At integration today it finds the two lines above.

## 8. Landed first time (Bob's condition 1, for model selection)

`codeteam-land M first-time [--days N] [--since <iso time>] [--json]`. One row per landed work order (not docs-* or
revert-*). **Landed first time** = no gate failure and no review sent back before it landed, and no finding (not
dropped) and no revert within N days of landing. `first_time` is `yes`, `no`, or `pending` until N days have passed.
N is 7 (`[land.review_after] first_time_days`). JSON fields: `wo, zone, feature, landed, review, gate_failures,
sent_back, findings, reverted, first_time`. `landed.log` rows now also carry `feature`, `blocking` and `fixes`, and
`review` is `after` for a work order that landed on the gate.

## 9. Settings (`[land.review_after]` in a team's manifest; all optional)

`enabled` (true), `first_time_days` (7), `feature_wait_hours` (4), `security` and `formats` (globs added to the
defaults), `owners` (default Kong, Perkins, Nagatha), `perkins` (the name, default Perkins).

## 10. Known gaps

- forge's work order trees have no CodeGraph index (0 of 11 today), so every forge code work order still waits for
  Kong (condition 3) until forge's trees are indexed.
- aimodel, bench, codegraph, codeteam and tessera have no Perkins: no security review after landing there, and a
  security path waits for Kong alone.
- Spec v5.1 needs this (Designer-Codeteam): §4 review, §6, §12 commands.
