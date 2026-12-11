# Review after landing: the interface (codeteam v5)
**Superseded by SPEC-branch-flow-v5.4 (Bob, 2026-11-10):** Kong reviews each work order before it lands (Stage 3), and the review after landing is removed. The text below is kept as the record.

Bob, 2026-11-09 (the brief "review after merge", approved with five conditions). For Designer-Model's role texts and
for every v5 team. `M` below is the team's manifest, e.g. `~/devlop/codeteam/teams/moot.toml`; the tool is
`codeteam-land`. Decisions D272 (codeteam v2/DECISIONS.md).

## 1. What changes

A work order lands when the gate passes: the type check, the tests of every zone it reaches, and the repo's gates.
No work order waits for Kong's Stage 5 review (D322). Kong reviews each landed work order on its own, in landing
order, and finishes it with `codeteam-land M reviewed <wo>`. Perkins and Nagatha review each **feature** after it lands
(D272). Findings are fixed forward as work orders.
As built at 929dd2c (D553-D565): Perkins gets no feature round; he reviews landed work when his orchestrator asks
(D561).

**Still reviewed before landing** (`land` prints the reason; the queue waits as it does today):

| Reason | Who must answer |
|---|---|
| Public interface: a changed declaration other zones call, or public API removed or changed | Kong |
| Contract file (`[land.contracts]`) | Kong |
| Data format or migration path | Kong |
| Security path | Kong **and** Perkins (where the team has Perkins) (as built at 929dd2c (D553-D565): Kong alone, at Stage 3; Perkins reviews nothing before landing) |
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

A land's `--fixes` is the whole list for the work order and for every `--with` member: a member's ids from an earlier
land or from `wo-tag` that the land does not name are dropped, so name them all on the land. `wo-tag --fixes` adds to
the list, and a land with no `--fixes` keeps it.

A feature name is letters, digits, `.`, `_`, `-`. **A work order with no tag is a feature of one**: its feature round
starts as soon as it lands. A tagged feature's round starts when none of its work orders is open and either
`feature-done` was said or its last landing is 4 hours old (`feature_wait_hours`). A work order tagged after its
feature was reviewed starts the next round. Kong's Stage 5 review is per work order, independently of these rounds.

## 3. What reviewers are told

Kong receives one `REQUEST` at a time, beginning `Stage 5 review, in landing order (N work orders): `. It lists each
work order's zone, feature, landed hash and command `git -C <repo> log --no-merges -p <B>..refs/landed/<wo>`.
Kong reviews each work order's own commits on its own, in that order. A work order landing while a REQUEST is
outstanding comes in the next REQUEST. The tool records its own work orders (docs passes, Kong's changelog lines and
reverts) and those landed before the Stage 5 cut-over as reviewed; it does not send them for review. Kong writes
`<ledger>/changelog/<wo>.md`, then runs `codeteam-land M reviewed <wo>`, recording `land/reviews/<wo>.json` as
`reviewed` or `reviewed, fixes open`.

Perkins and Nagatha receive one `REQUEST` per owner per landing batch, from `codeteam`, beginning
`Review after landing (N features): `, then for each feature: `feature <name> round <n>: <wo> (zone <zone>, <hash>,
passed integration check); ...; findings file <path>`, then the commands below. Diff of one work
order: `git -C <repo> log --no-merges -p <base>..refs/landed/<wo>`. Nagatha's also names the layer check and the
validation results by commit (`land/validation-results.jsonl`).
As built at 929dd2c (D553-D565): Perkins receives no such REQUEST; he reads the landed diff when his orchestrator
asks and files findings with `finding` (D561).

Feature owners: Perkins and Nagatha where the team has them as assistants. Today: moot has both; forge and
fulcrum have Nagatha; aimodel, bench, codegraph, codeteam and tessera have neither.
As built at 929dd2c (D553-D565): Perkins is not a feature owner; `owners()` leaves him out (D561).

## 4. Findings

**File:** `<team root>/land/findings/<feature>.json` for a v5.4 feature, `<change>.json` (the published change ID)
under v5.5, `<wo>.json` for tool findings: a JSON list, one entry per finding. Read it before filing. Write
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
| Kong finished reviewing a work order | `codeteam-land M reviewed <wo>` |
| Perkins or Nagatha finished reviewing a feature's latest round | `codeteam-land M reviewed <feature>` |

Under `[land] v55`, `findings` without a feature also lists the findings Kong sent back (`send-back`, kept in `sent-back/<change_id>.json`) that he has not approved since, filtered by `--zone` (`--open` does not filter them); in text as `sent-back` lines after the rest, and with `--json` the output is an object `{"findings": [...], "sent_back": [...]}` instead of a list.

**Every finding names its work orders** (Bob's condition 1): `--wo` is required, and each must be a landed work order
of that feature. `finding` prints the id.

## 5. The fix-forward REQUEST

A new finding sends one `REQUEST` from `codeteam`. A guard (Kong) finding goes to `Coord-<zone>`, or to the
orchestrator when the zone is `orc`, with route text `Route as a work order`. A finding from another reviewer
(Perkins or Nagatha) goes to the orchestrator, with route text `Route to Coord-<zone> as a work order`:

```
FIX-FORWARD <id> | zone <zone> | work orders <wo>, <wo2> | sev <n> <kind> | <where>: <what> | belongs: <belongs> | from <owner>. <route>; it lands with codeteam-land M land <wo> --fixes <id>. Not real: codeteam-land M finding-drop <id> --reason <why>.
```

(`| belongs: …` is left out when not given.) For findings the orchestrator receives, the orchestrator sends them to
`Coord-<zone>`, never to a lead. The coordinator dispatches it as any work order and queues it with `--fixes <id>`;
its landing closes the finding.

## 6. Versions, dates and changelog entries (Bob's condition 4; changed 2026-11-10, decision 307)

No document is touched after a landing. For a team with `[land.docs] enabled`, each landing records the version level
each governed document is owed (`land/docs-pending.jsonl`), and `promote` stamps them once:

- **The level.** The work order states it: a commit line `Doc-Level: major|minor|patch` for every governed document it
  changed, or `Doc-Level: <repo path> <level>` for one document (it wins over the general line); a coordinator can
  add `land <wo> --doc-level <level> [--doc <path>]`. With none stated, a version the work order set by hand is left
  to it; otherwise the tool judges (MAJOR for removed or changed public declarations, MINOR for added ones, on the
  zone's SPEC and INTERFACE; PATCH for a governed document that changed). A zone's SPEC and INTERFACE move together.
- **At promote.** One work order, `docs-stamp-<hash>`: each document goes to the highest level owed since the last
  promotion, applied once to its version at that promotion (a document already at or past that number is left); its
  date is today; each work order's entry is appended to `<STEM>_CHANGELOG.md` beside the document (one file for a
  zone's SPEC and INTERFACE; merged by union), and a `## Changelog` section still in a document moves there. The entry
  is Kong's line (`<Kong's ledger>/changelog/<wo>.md`) when he has written it, else the work order's first commit
  subject. The stamp lands on integration (documents only); Stage 7 still promotes the validated commit, never the stamp
  in its place. The stamp reaches the base with a later Stage 7 once Stage 6 passes on a commit containing it. A promotion
  never waits for it, and a failed stamp does not stop it.
- **Dependent zones.** After a landing that changed a zone's SPEC or INTERFACE, each zone that depends on it and has no
  open work order gets one line in `<its ledger>/reports/dependency-changes.md` (zones with an open work order are told
  by the landing notice). No message is sent.

## 7. The layer check (Nagatha)

`codeteam-land M layers [--ref <ref>] [--feature <feature>] [--json]`, at landing by default (integration under `[land] v55`, which has no landing branch); `--feature` lists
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
defaults), `owners` (feature reviewers, default Perkins and Nagatha; the guard is excluded), `perkins` (the name,
default Perkins).
As built at 929dd2c (D553-D565): `owners()` leaves Perkins out, so he gets no feature round (D561).

## 10. Known gaps

- forge's work order trees have no CodeGraph index (0 of 11 today), so every forge code work order still waits for
  Kong (condition 3) until forge's trees are indexed.
- aimodel, bench, codegraph, codeteam and tessera have no Perkins: no security review after landing there, and a
  security path waits for Kong alone.
- Spec v5.1 needs this (Designer-Codeteam): §4 review, §6, §12 commands.
