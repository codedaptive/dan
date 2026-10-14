# SubstrateTypes: agent guide

Owner lane: `SubstrateTypes` (session `Orc-SubstrateTypes`), branch
`ctt/lane/SubstrateTypes`. The contract lives in
`docs/reference/SUBSTRATETYPES_SPEC.md` (behaviour, invariants) and
`docs/reference/SUBSTRATETYPES_INTERFACE.md` (signatures, Swift/Rust
concordance). This file is the working map; where it and those two
disagree, the code is checked and the disagreement is reported.

## Purpose

Layer 1 of the four-package substrate (I-30): the value types every
substrate boundary speaks, plus the scalar reference arithmetic that is
inseparable from them.

- Values: `Fingerprint256`, `HLC`, `Row`, `RowBitmaps`, `AuditEvent`,
  the G-Set audit log, the matrix carriers, recall result tuples, the
  node-integrity types (`ContentHash`, `MerkleRoot`, `SnapshotId`,
  `AsOfCoordinate`, `MerkleDomain`).
- Scalar reference compute: `Hamming`, `SimHash`, `ORReduce`,
  `BitwiseArithmetic`, `FNV`, `Jaccard`, `EpochMillis`, plus the
  `HLCGenerator` clock. These are the oracle every hardware fast path
  in SubstrateKernel must match bit for bit (I-7, I-25).

A peer that ports this package alone can deserialize another peer's
audit events and rebuild its rows. It is a Lib: no managed state, no
actors, no lifecycle, no I/O, no logging, no `Date()` call.

## Boundary

Inside the wall: `packages/libs/SubstrateTypes/` only.

| Belongs here | Belongs elsewhere |
|---|---|
| Value types, enums, layout constants, wire encodings | SIMD / NEON / BNNS / Metal fast paths: `SubstrateKernel` |
| Scalar reference of each algebra primitive (one definition each) | ML over these types (Bradley-Terry, NMF, FFT, audit-log fold, matrix decay, `FloatSimHash` plane generation): `SubstrateML` |
| `RowState` / `RowVerb` / `RowStateError` enums | The row-state automaton, the twelve verbs, `AuditGate`: `SubstrateLib` |
| `GSetAuditLog` CRDT shape and merge | Persistence schema for any of these: `PersistenceKit` |
| `LatticeAnchor` as an opaque value | Lattice validation: `EngramLib` (I-16) |

Never here: I/O, OSLog, a dependency on any other in-repo package,
a third-party Swift dependency, a call to `Date()` (callers pass `now`).
A change that needs any of those is in the wrong package.

## Public surface

Swift: everything `public` in `Sources/SubstrateTypes/`, one file per
type family. Rust: the modules declared in `rust/src/lib.rs`; the main
types are re-exported at the crate root, the algebra free functions are
reached by module path (`hamming::distance`, `fnv::hash64`, ...).

| Family | Swift | Rust |
|---|---|---|
| Fingerprint | `Fingerprint256` (+ `wireBytes`, `init(wireBytes:)`, `toBytes`/`fromBytes`, `zip4`/`map4`/`reduce4`/`popcount`, batch forms), `Fingerprint256Error` | `Fingerprint256`, `Fingerprint256Error` (`fingerprint256.rs`) |
| Clock | `HLC` (`wireBytes`, `init(wireBytes:)`, `packed`, `init(packed:)`, `advanced()`), `HLCGenerator` (`send`, `receive`, `currentTime`), `HLCError` | `HLC` (`wire_bytes`, `from_wire_bytes`, `packed`, `from_packed`), `HLCGenerator`, `HLCError` (`hlc.rs`) |
| Time | `TimeRange`, `EpochMillis.from(_ date:)`, `AsOfCoordinate` | `TimeRange`, `epoch_millis::epoch_millis_from_secs`, `AsOfCoordinate` |
| Rows | `RowId` (= `UUID`), `Row`, `RowBitmaps`, `BitVector216`, `NounType` | `RowId` (`u128` newtype), `Row`, `RowBitmaps`, `BitVector216`, `NounType` |
| Lifecycle | `RowState`, `RowStateCluster`, `RowVerb`, `RowStateError` | same names (`row_state.rs`) |
| Audit | `AuditEvent`; `GSetAuditLog`, `AuditEntry`, `AuditVerb`, `AuditValue` | `AuditEvent`; `gset::{GSetAuditLog, AuditEntry, AuditVerb, AuditValue}` |
| Lattice | `LatticeAnchor` (`udc`, `udcQid`) | `LatticeAnchor` (`udc`, `udc_qid`, `fnv1a64`) |
| Matrices | `MatrixF`, `MatrixC`, `MatrixO` + `CooccurrenceKey`, `MatrixT` + `CausalityKey`, `ThreeDBitTensor`, `CountVector256` | same names; tensor in `bit_tensor.rs`, count vector in `count_vector.rs` |
| Recall | `RecallScore`, `DistanceBreakdown`, `RecallResult`, `RowProjection` | same (`recall_types.rs`) |
| SimHash | `Hyperplane`, `HyperplaneFamily`, `FloatSimHashPlanes`, `SimHash`, `SimHashInput` | `hyperplane`, `float_simhash_planes`, `simhash` modules |
| Algebra | `Hamming` (+ `HammingDistance` alias), `BlockMask`, `ORReduce`, `BitwiseArithmetic`, `FingerprintBuilder`, `FNV`, `Jaccard` | `hamming`, `block_mask`, `or_reduce`, `bitwise`, `fnv`, `jaccard` |
| Node integrity | `ContentHash`, `MerkleRoot`, `SnapshotId` and their error enums; `MerkleDomain` (namespace of four `UInt8` tags) | same (`content_hash.rs`, `merkle_root.rs`, `snapshot_id.rs`, `merkle_domain.rs`) |

Full signatures, errors and the concordance table:
`docs/reference/SUBSTRATETYPES_INTERFACE.md` §2 to §7.

## Internal map

```
packages/libs/SubstrateTypes/
├── Package.swift                 swift-tools 6.2, macOS 27 / iOS 27, no dependencies
├── Sources/SubstrateTypes/       32 Swift files, one per type family
├── Tests/SubstrateTypesTests/    Swift Testing suites, one per family (189 @Test declared)
├── Tests/Conformance/
│   └── epoch_millis_rounding.json   shared vectors; also read by AriaMcpKit (Swift
│                                    AriaV2InstantTests, Rust fixture) and PersistenceKit
│                                    (TimestampMillisecondRoundTripTests)
├── rust/
│   ├── Cargo.toml                crate substrate-types; optional serde, serde_repr,
│   │                             serde-big-array behind feature serde-support
│   └── src/                      32 modules; tests are in-module #[cfg(test)] (149 #[test] declared)
├── README.md, SKILL.md           consumer-facing orientation
└── AGENTS.md                     this file
```

Swift file to Rust module, where the names differ: `ThreeDBitTensor.swift`
→ `bit_tensor.rs`; `CountVector256.swift` → `count_vector.rs`;
`GSetAuditLog.swift` → `gset.rs`; `HyperplaneFamily.swift` →
`hyperplane.rs`; `BitwiseArithmetic.swift` → `bitwise.rs`;
`RecallTypes.swift` → `recall_types.rs`. Every other file maps by
snake-casing the name.

## Invariants

These are load-bearing. Breaking one breaks the conformance gate for
every dependent package.

1. **Bit identity across ports (I-7).** Same inputs give the same bits in
   Swift and Rust. The scalar code here is the oracle for SubstrateKernel.
2. **One algebraic definition per primitive (I-25).** Hamming, SimHash,
   OR-reduce, FNV, Jaccard each have exactly one definition, here.
3. **Wire formats are frozen.**
   - `Fingerprint256`: 32 bytes, block0 first, each block little-endian.
   - `HLC`: 16 bytes, physicalTime i64 LE, logicalCount i32 LE,
     nodeID i32 LE. `packed` is the lossy 8-byte form (node low 8 bits
     << 56, logical low 16 bits << 40, physical low 40 bits).
   - `AsOfCoordinate` JSON: `{"kind":"present"}` /
     `{"kind":"asOf","hlc":{...}}`.
   - `ContentHash`, `MerkleRoot`: 32 bytes, 64-char hex in Codable/serde.
4. **Raw values are never renumbered.** `NounType` 0 to 7;
   `RowState` scale-gapped 0 to 3 / 16 to 19 / 32 to 33 so
   `cluster = (raw >> 4) & 0x3`; `MerkleDomain` constants 0x00 to 0x03;
   `BlockMask` bits 0 to 3.
5. **Closed vocabularies.** `RowVerb` is the twelve automaton verbs
   (I-22); a new one needs a cookbook amendment.
6. **Bitmaps are `Int64`.** `RowBitmaps` is three `Int64` columns read as
   a 36-field by 6-bit grid (216 bits, I-2); `BitVector216` is its
   27-byte wire form (I-3). No `Bool` stored property on any entity.
7. **G-Set is append-only (I-20).** Entries are never updated or removed;
   merge dedups on the 32-byte content id.
8. **One `HLCGenerator` per estate (I-28).** HLC order is total; equality
   needs all three fields.
9. **Determinism.** No clock reads, no randomness without a passed seed
   (`HyperplaneFamily.generate(seed:...)`). Two initializers draw a
   random UUID by design: `SnapshotId()` and the `eventID` default of
   `AuditEvent.init` (pass `eventID` for a deterministic event).
10. **Extend at the end.** A new field goes last, the wire encoding tests
    are updated in both ports in the same change, and the interface
    document is bumped.

## Dependencies and consumers

Depends on: nothing in the repo. Swift `Foundation`; Rust `std`, with
`serde`, `serde_repr`, `serde-big-array` optional behind `serde-support`.

Consumed by (manifests that name it, both ports unless noted):

- Substrate family: SubstrateKernel, SubstrateML, SubstrateLib.
- Libs: EngramLib.
- Kits: AriaMcpKit, CognitionKit, ConvergenceKit, CorpusKit (also
  `rust-providers`), GeniusLocusKit (also `rust-migrations`), LocusKit,
  NeuronKit, PersistenceKit, QueueKit, SynapseKit, VaultKit.
- Apps and tools: `apps/mootx01`, `apps/moot-math-speedtest`,
  `tools/moot-pump` (Swift), and the substrate-math validation harness
  under `docs/validation/`.

So a change to a public symbol or a wire format here has a radius of
nearly the whole repo. Run `graft callers <symbol> --depth all` and
`graft grep "<symbol>"` before cutting any change, and treat any caller
outside this directory as a cross-lane REQUEST.

## Swift and Rust mapping

| Swift idiom | Rust idiom |
|---|---|
| Caseless `enum` namespace with static funcs (`Hamming.distance(a, b, blocks:)`) | Module free functions (`hamming::distance(&a, &b, mask_u8)`) |
| `camelCase` fields and cases (`physicalTime`, `.kgFact`) | `snake_case` fields, `PascalCase` variants (`physical_time`, `KGFact`) |
| `BlockMask: OptionSet` | `BlockMask` transparent `u8` newtype; free fns take `BlockMask::ALL.bits()` |
| `RowId = UUID` | `RowId(u128)`, byte-equivalent 16 bytes |
| `SnapshotId` wraps `UUID`, random `init()` | wraps `[u8; 16]`, `from_bytes` |
| `EpochMillis.from(Date)` | `epoch_millis_from_secs(f64)`; same rule: round half away from zero, NaN to 0, clamp to i64 |
| `throws` with error enums | `Result<_, ErrorEnum>` |
| `Codable` | `serde` derives, only with `serde-support` |

Port-only helpers, allowed by the concordance: Swift `HLC.init(nodeId:)`
alias; Rust `RowState::from_raw`, `LatticeAnchor::fnv1a64`,
`RecallResult::simple`. A behaviour present in one port and not the
other is otherwise a conformance gap, not a style choice.

## Validation commands

Only through `make` from the repo root (`/Users/bob/devlop/ctt/SubstrateTypes`);
a bare `swift` or `cargo` call is refused by the hook.

```bash
make test-one DIR=packages/libs/SubstrateTypes        # Swift suite
make test-one DIR=packages/libs/SubstrateTypes/rust   # Rust suite
make build-one DIR=packages/libs/SubstrateTypes       # Swift build only
make build-one DIR=packages/libs/SubstrateTypes/rust  # Rust build only
make test-changed BASE=<ref>                          # what a diff touched
```

A change to a public symbol or wire format is not validated by this
package alone: run `make test-one` on each consumer `graft callers`
names, or `make test-swift` / `make test-rust` when the radius is wide.
Before commit: `graft build .` then `graft callers` / `graft grep` on
every added symbol to prove it is wired.

## Known drift (reported, not yet fixed)

Found while writing this file on 2026-10-13; each is a finding for a
follow-up change, not something silently corrected here:

- `SUBSTRATETYPES_INTERFACE.md` §2, §4 and the §7 concordance row name `Fingerprint256Error.invalidByteCount(expected:got:)`;
  both ports have `invalidWireLength(Int)` / `InvalidWireLength(usize)`.
- `SUBSTRATETYPES_INTERFACE.md` §1 says `rust/tests/` exists and
  `Cargo.toml` declares `serde_json` and `uuid`; there is no `rust/tests/`
  and the only dependencies are the three optional serde crates.
- `SUBSTRATETYPES_INTERFACE.md` §5 lists `Fingerprint256Tests.swift`
  (the file is `Fingerprint256CombinatorsTests.swift`) and puts shared
  vectors at the SubstrateLib root (the epoch-millis vectors are in this
  package's `Tests/Conformance/`).
- `Package.swift` header comment and `SKILL.md` name `RowLite`,
  `RowStateValue`, `MutationKind`, `PairingScope`, `GeneratedByClass`;
  none exists in either port.
- `README.md` describes a temporary `@_exported` re-export from
  SubstrateLib; `Package.swift` says the split completed 2026-05-29 and
  nothing re-exports.
- `rust/Cargo.toml` describes the crate as "zero compute" and both it
  and `lib.rs` carry version `1.0.0-skeleton`; the crate carries the
  scalar reference compute.
