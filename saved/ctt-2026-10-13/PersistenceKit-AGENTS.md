---
title: PersistenceKit agent guide
version: v0.1
status: draft
date: 2026-10-13
description: "Working guide for agents changing PersistenceKit: purpose, boundary, public surface, internal map, invariants, dependencies, Swift/Rust mapping, and validation commands."
---

# PersistenceKit: agent guide

This file tells an agent what PersistenceKit is, where its edges are, and how
to change it safely. It is a map. The contract lives in two documents, and
they win where this file disagrees:

- `docs/reference/PERSISTENCEKIT_SPEC.md`: behaviour and invariants
- `docs/reference/PERSISTENCEKIT_INTERFACE.md`: the public API in both ports

`README.md`, `rust/README.md` and `docs/INTERFACE_DOCTRINE.md` in this
directory are older and still describe things that were removed, such as
`VectorIndex` and pgvector, and in the READMEs also sqlite-vec /
`CSQLiteVec`. Do not take facts from them without checking the code. See "Known document
drift" at the end.

## Changelog

- v0.1 (2026-10-13): first version, written from the code at `8ef87afc1`.

## 1. Purpose

PersistenceKit is the substrate's storage layer. It answers one question:
where do the durable bits for this estate live on this device?

A kit that stores rows, blobs or audit events talks to one protocol,
`Storage`, and never to a database driver. `Storage` gives access to:

| Sub-store | Job |
|---|---|
| `RowStore` | Typed row reads and writes. Predicates are a closed enum. |
| `BlobStore` | Opaque bytes by key. |
| `AuditLog` | Append-only, HLC-ordered event storage. Re-appending the same `(eventID, hlc)` does nothing. |
| `StorageObserver` | Change notification for each table and for blobs. |
| `DatasetStore` | Typed tables for user datasets (`ds_<uuid>`). All three backends implement it in both ports (Swift `PostgreSQLDatasetStore`, Rust `PgDatasetStore`). The protocol default throws `featureGated("datasetStore")` only for third-party conformers. |

Three backends implement it in both ports: **SQLite** (file-backed, WAL,
vendored SQLCipher), **PostgreSQL** (pooled), and **InMemory** (used for tests
and as the conformance reference).

PersistenceKit does **not** own:

- **Vector search.** SynapseKit owns dense k-NN. Every backend must still
  store vector payloads through `RowStore`/`BlobStore` (SPEC I-1a).
- **CRDT rules and audit-event identity** (eventID, HLC assignment).
  GeniusLocusKit owns these.
- **Sync across devices or estates.** ConvergenceKit owns this.
  PersistenceKit does ship `PersistenceKitReplication`, but that only copies
  storage to storage.
- **Any consumer's schema.** Each kit declares its own `SchemaDeclaration`.

## 2. Boundary

- **Walls.** This lane writes only under `packages/kits/PersistenceKit/`.
  `docs/reference/PERSISTENCEKIT_SPEC.md` and `PERSISTENCEKIT_INTERFACE.md`
  are this kit's contract documents. Any change to the public surface must
  update both in the same change, with a front-matter version bump and a
  changelog entry (VERSIONING.md §5).
- **Consumers should use protocols only.** A consumer holds
  `any Storage` / `&dyn Storage`, and the composition layer (GeniusLocusKit,
  apps, tools) opens estates. Production code outside the composition layer
  also constructs backends directly. Examples measured on 2026-10-13:
  - CorpusKit queue stores, in both ports.
  - ObserverSink, in both ports.
  - The NeuronKit autonomic governor (Rust).
  - The AriaMcpKit estate registry (Rust).
  - LocusKit's estate and its in-memory drawer store (Rust), and its estate
    fixture (Swift).
  - `examples/SidecarDemo`.

  This list is not complete. Before a backend constructor change, build the
  blast radius from the graph.
  - The patterns are regular expressions, so escape the parentheses:
    `SQLiteStorage\(`, `SqliteStorage::new`, `PostgreSQLStorage\(`,
    `PostgresStorage::new`, `InMemoryStorage\(`, `InMemoryStorage::`.
  - Run them from the repository root.
  - An unscoped `graft grep` stops at its hit cap. Several of these patterns
    exceed the cap repo-wide, which hides real sites.
  - So run each pattern once per package with `--in <package path>`, for
    example `graft grep 'SQLiteStorage\(' --in packages/libs/ObserverSink`.
    Cover every consumer in §6, in both ports.
- **No SQL leaves the kit.** SQL reaches a backend only through
  `SchemaOperation.custom(sqlite:postgresql:)`, the explicit migration escape
  hatch.
- **Layering points one way.** PersistenceKit depends only on the floor libs
  listed in §6. A kit above it is never imported here. The hash function for
  `HashingRowStore` and the parent chain for `CachingRowStore` arrive as
  callbacks for exactly this reason.
- **Changes that cross the wall** (a consumer call site, a lib manifest,
  `docs/engineering/`) go through the lane channel as a REQUEST to the owning
  lane.

## 3. Public surface

The full list, with signatures in both ports, is in
PERSISTENCEKIT_INTERFACE.md §2 (Tier 1 is what consumers use; Tier 2 is a
partial table of contents last measured 2026-06-03, so it omits current
public types such as `SQLiteShard`, `KeychainKeyStore` and the erasure
types) and §7 (how Swift names map to Rust names).
The groups:

| Group | Types / entry points |
|---|---|
| Storage seam | `Storage`, `StorageTransaction`, `IsolationLevel`, `RowStore`, `BlobStore`, `AuditLog`, `StorageObserver`, `DatasetStore`, `NoOpObserver` |
| Value model | `TypedValue` (13 cases), `ColumnType` (11), `Column`, `StorageRow`, `RowHandle`, `RowKey`, `BlobKey` |
| Queries | `StoragePredicate` (closed: logical, comparison, bitmap, plus the rendering case `.literal`), `OrderClause`, `OrderDirection`, bounded IN lists (`queryIn`/`updateIn`/`deleteIn`; Rust `*_in_chunks`, 900 values per statement), as-of reads (`query(asOf:)`, gated) |
| Schema | `SchemaDeclaration`, `TableDeclaration`, `ColumnDeclaration`, `ColumnRole`, `IndexDeclaration` (partial-index predicate), `GeneratedColumn`, `GeneratedExpression`, `Migration`, `SchemaOperation` (includes `rebuildTable`), `SchemaKitRenameOutcome` |
| Configuration | `EstateConfiguration`, `BackendConfiguration`, `EstateCacheConfig`, `EstateEncryptionConfig`, `EncryptionMode`, `NovelTokenTaggerChoice`, `ResidencyHint`, `ResidentIndexBudget` |
| Change events | `StorageEvent`, `TableChange` (with `origin` and `changedColumns`), `BlobEvent`, `BlobChange` |
| Decorators | `CachingRowStore` + `ParentChainProvider` + `CacheInvalidator`; `HashingRowStore` + `HashOnWriteConfig` + `ContentHashProvider` + `HashParentChainProvider` + `DirtyChainEvent` |
| Utilities | `ISO8601` / `timestamp` (the timestamp text codec, SPEC I-3), `RowKeyDerivation` / `deterministic_row_key` (SPEC §10), layout signatures (Swift `layoutSignatureText()` / `layoutSignatureDigest()` on `SchemaDeclaration` and `TableDeclaration`; Rust `layout_signature_text` / `layout_signature_digest`), `DatabaseInventory` / `capture_inventory`, `InventorySnapshot*` |
| Capabilities | `StorageIntrospection` + `StorageStats` (SPEC §8), `StorageMaintenance` + reports (SPEC §11), self-report telemetry (Swift free function `reportStorageStats(_:estateID:now:)`, Rust `report_storage_stats`, SPEC §9) |
| Snapshots and GC | `SnapshotId`, `SnapshotRecord`, `SnapshotAttestation`, `SnapshotTables`, `SnapshotSchema`, `SnapshotRegistryOps`, `GCPin` |
| Erasure (Swift only) | `ErasureLedgerEntry`, `ErasureOverlay`, `ErasureOverlayConfig` |
| Replication module | `StorageReplicator` (full snapshot: `replicate`/`flush`/`hydrate`), `IncrementalReplicationSession`, `IncrementalSyncOutcome`, `DirtySet`, `DirtyDrain` (public in Rust only; internal in Swift), `BlobDirtySet`, `ReplicationCursor`, `ReplicationError` |
| Errors | `StorageError` (17 cases in both ports) |
| Backends | `InMemoryStorage`, `SQLiteStorage` (and the public `SQLiteShard` and `KeychainKeyStore`), `PostgreSQLStorage` |

Swift products: `PersistenceKit`, `PersistenceKitInMemory`,
`PersistenceKitSQLite`, `PersistenceKitPostgreSQL`,
`PersistenceKitReplication`, `SQLCipher` (exported so that a binary links only
one SQLite engine), and `PersistenceKitTestSupport` (a test-only faulting
decorator, never imported by production code).

Rust crate: `persistence-kit` (lib `persistence_kit`). The `test-support`
feature turns on `test_support` (FaultCell, FaultingRowStore,
FaultingStorage). Replication is used by module path
(`persistence_kit::replication`, `::incremental_replication`) and is not
re-exported at the crate root.

**Adding a case to a closed type is a breaking change.** This applies to
`TypedValue`, `ColumnType`, `StoragePredicate`, `SchemaOperation` and
`StorageError`. Every backend matches these exhaustively, so a new case must
reach all three backends in **both ports** in the same change (SPEC I-4, I-5).

## 4. Internal map

### Swift (`Sources/`)

| Target | Files | What lives there |
|---|---|---|
| `PersistenceKit` | `Storage`, `RowStore`, `BlobStore`, `AuditLog`, `StorageObserver`, `Transaction`, `TransactionOwnership` (package) | Protocols, protocol defaults, and transaction-ownership bookkeeping |
| | `TypedValue`, `Column`, `Predicate`, `Schema`, `GeneratedColumn`, `ISO8601`, `RowKeyDerivation`, `InListChunking` | Value model, predicate and schema algebra, codecs |
| | `EstateConfiguration`, `EstateCacheConfig`, `EncryptionMode`, `NovelTokenTaggerChoice` | Per-estate configuration |
| | `CachingRowStore`, `CacheInvalidator`, `HashingRowStore` | Row-store decorators |
| | `RowCrypto` (package: `AeadProvider`, `CryptoKitAeadProvider`, `RowCrypto`) | The AES-GCM-256 seam for encryption modes 2 and 3 |
| | `DatasetStore`, `DatasetSortOrder` | Dataset contract and sort-order rules |
| | `SnapshotRegistry`, `GCPin`, `ErasureLedger`, `ErasureOverlay` | Snapshot, garbage-collection pin, and erasure primitives |
| | `StorageIntrospection`, `StorageMaintenance`, `PersistenceKitTelemetry`, `DatabaseInventory`, `InventorySnapshot`, `SchemaLayoutSignature` | Optional capabilities and diagnostics |
| | `StorageError`, `NoOpObserver` | |
| `PersistenceKitInMemory` | `InMemoryStorage` (the bulk), `InMemoryRowStore`, `PredicateEvaluator`, `InMemoryDatasetStore`, `InMemoryObserver`, `InMemoryAuditLog`, `InMemoryBlobStore` | The reference backend. It evaluates predicates in Swift. |
| `PersistenceKitSQLite` | `SQLiteStorage` (2.9k lines: open, migrate, transactions, crypto seam, writes), `+Geometry`, `SQLiteConnection`, `SQLiteStores`, `SQLiteSchema` (DDL), `SQLitePredicateCompiler`, `SQLiteIdentifierValidator`, `SQLiteObserver`, `SQLiteDatasetStore`, `SQLiteShard`, `KeychainKeyStore` | The production Apple backend |
| `PersistenceKitPostgreSQL` | `PostgreSQLStorage`, `PostgreSQLStores`, `PostgreSQLConnection`, `PostgreSQLPool` (TLS through NIOSSL), `PostgreSQLSchema`, `PostgreSQLPredicateCompiler`, `PostgreSQLIdentifierValidator`, `PostgreSQLDatasetStore`, `PostgreSQLSkipLog` | Server backend built on PostgresNIO |
| `PersistenceKitReplication` | `StorageReplicator`, `IncrementalReplicationSession`, `ReplicationTypes` | Storage-to-storage replication |
| `SQLCipher` | `sqlite3.c` amalgamation, `include/`, `PrivacyInfo.xcprivacy` | Vendored engine. **Never hand-edit it.** The `cSettings` in `Package.swift` carry the reasons for each flag. |

### Rust (`rust/src/`)

One crate. The modules line up with the Swift files of the same name:
`storage`, `row_store`, `blob_store`, `audit_log`, `observer`, `types`,
`predicate`, `schema`, `generated_column`, `error`, `timestamp`,
`row_key_derivation`, `in_list`, `cache_config`, `caching_row_store`,
`cache_invalidator`, `hashing_row_store`, `encryption` (the AEAD seam and
install key), `estate_migration` (re-exports the `estate-encryption` crate),
`dataset_store`, `snapshot_registry`, `gc_pin`, `introspection`,
`maintenance`, `telemetry`, `layout_signature`, `database_inventory`,
`inventory_snapshot`, `replication`, `incremental_replication`,
`tx_coordinator` (private), and `test_support` (feature-gated).

The backends are `inmemory.rs`, `sqlite.rs` (6.6k lines) and
`postgres.rs` (5.4k lines), plus `postgres_tls.rs`.

### Tests

- **Swift.** One test target per area (core, three backends, replication, dataset, conformance): `Tests/PersistenceKit{,InMemory,SQLite,PostgreSQL,Replication,Dataset,Conformance}Tests/`.
  The shared fixture runner is `Tests/PersistenceKitConformance/ConformanceRunner.swift`.
  `GlobalTestLock` serialises the telemetry tests.
- **Rust.** In-crate `*_tests.rs` files under `#[cfg(test)]`, and integration
  tests in `rust/tests/`. The shared battery is `rust/tests/conformance/mod.rs`,
  driven by `inmemory_conformance.rs`, `sqlite_conformance.rs` and
  `postgres_conformance.rs`.
- **Shared vectors.** `Tests/Conformance/*.tsv` holds dataset sort order,
  PostgreSQL bind values and migration SQL, and timestamp text edges and
  refusals. Both ports read these files. Change them only together with both
  readers.

## 5. Invariants

Each item below names its SPEC number. Read the SPEC text before you touch the
area.

- **I-1: one protocol, swappable backends.** Backends may differ in file
  format and speed. They must never differ in the result a caller sees.
- **I-1a: vector payloads are stored, never searched.** Every backend
  round-trips binary 32-byte and float32 384-dimension payloads, hydrates them
  in bulk, counts them, and deletes them. There is no k-NN here.
- **I-2: raw SQLite, never Core Data.**
- **I-3: dates are ISO-8601 UTC text, never REAL.**
  - In SQLite the format is `YYYY-MM-DDTHH:MM:SS.fffZ` with exactly three
    fraction digits, and both ports write identical bytes.
  - PostgreSQL stores timestamps in its native `TIMESTAMPTZ` type.
  - Go through the codec (`ISO8601` / `timestamp`); never format by hand.
- **I-3a / I-3b: a read error never turns into NULL.** Strict reads raise
  `corruptStoredValue`. `querySkipCorrupt` skips the bad row, counts it, and
  logs it without logging the value. Every wrapper store passes this call
  through. `CachingRowStore` never caches a lenient result.
- **I-3c: SQLite TEXT is bound and read by byte count.** An embedded NUL
  survives the round trip.
- **I-4 / I-5: the value model and the predicate algebra are closed.**
- **I-6: the audit log is append-only and idempotent on `(eventID, hlc)`.**
- **I-7 / I-7a / I-7b: migrations run forward only, one transaction per
  migration, and stop at the first failure.**
  - `renameSchemaKit` moves the schema-version row when a kit changes its id.
  - `addColumn` and `dropColumn` are idempotent.
  - Any change to the `kg_facts` or `drawers` layout on a populated estate
    needs a migration delivered through `mootx01 upgrade`.
- **I-8: no `Bool` stored property on entities.** Booleans live in `Int64`
  bitmaps and are queried through `bitmaskAll`, `bitmaskAny`, `bitmaskNone`
  and `bitwiseEq`.
- **I-9: one `EstateConfiguration` opens one `Storage` for one estate.** A
  PostgreSQL pool is fixed-size.
- **I-11 / I-12 / I-13: the cache is invisible and fails closed.**
  - Caching is off by default.
  - Sensitivity is read from bits 30-35 of the `provenance` bitmap:
    `(provenance >> 30) & 0x3F`.
    - The raw values 0, 16, 32 and 48 map to ordinals 0 to 3 (Normal,
      Elevated, Restricted, Secret).
    - Secret rows are never cached.
    - Any other raw value fails closed: the row is not cached.
    - Code: `CachingRowStore.swift:580` and `caching_row_store.rs:213`. The
      SPEC text is stale; see drift item 13.
  - Consumers never construct cache types.
- **I-14: the ports match.** Both ports have the same value model, predicate
  algebra, schema, three backends and transactions. The one sanctioned
  difference is that Rust `transaction` is non-generic so that
  `dyn Storage` stays object-safe.
- **I-20: the novel-token tagger is fixed when the estate is created.** In
  Rust, `NlTagger` is rejected with `InvalidConfiguration`.
- **I-21: every caller-supplied identifier is validated before any SQL is
  built.** The pattern is `[A-Za-z_][A-Za-z0-9_]*`.
  - Rust has one implementation: `validate_sql_identifier` in `error.rs`.
    `validate_dataset_column_identifier` delegates to it.
  - Swift has three copies of the rule:
    - `validateSQLIdentifier` in `SQLiteIdentifierValidator.swift`
    - `validatePSQLIdentifier` in `PostgreSQLIdentifierValidator.swift`
    - the public `validateDatasetColumnIdentifier` in `DatasetStore.swift`
  - Never add another copy. See drift item 8.
- **I-22 (residency rule):** `ResidencyHint` (default `.ramResident`) and
  `ResidentIndexBudget` (default `.systemFraction(0.25)`) are defined here
  but enforced by the consuming kits. SPEC uses the number I-22 twice; see
  drift item 4.
- **I-22 (CAND-052): the SQLite file is protected.**
  - A database path that is a symlink is refused.
  - New files are created with mode 0600.
  - On Apple, Data Protection is applied after open.
- **I-23 to I-27: dataset rules.**
  - Table names are generated as `ds_<hex>`.
  - Column names are validated and the operation fails closed.
  - Collation is BINARY.
  - Rows are pre-sorted by primary key.
  - `columnStats` returns f64 for float columns.
- **I-28: a primary key is its exact stored value.** TEXT keys compare by
  bytes and are never case-folded. Swift writes UUIDs uppercase and Rust
  lowercase, so the two spellings are two rows by design.
- **Introspection (I-15 to I-19).** It only adds information. `stats(now:)`
  takes `now` as a parameter. WAL frames are counted from the filesystem.
  The rollback counter survives a rollback.
- **Repo-wide rules.**
  - Every computation is deterministic: pass `now` in, never call `Date()`.
  - Errors are `StorageError`.
  - Swift logs through OSLog using the product subsystem.
  - Swift tests use Swift Testing.
  - Kits take no new external package without per-crate approval. The
    approved ones today are postgres-nio, swift-nio-ssl, rusqlite
    (bundled SQLCipher), postgres, postgres-native-tls / native-tls, aes-gcm
    (pinned to `=0.10.3`), chrono, uuid, and libc.

## 6. Dependencies and consumers

**Depends on**

| Port | In-repo | External |
|---|---|---|
| Swift | `libs/SubstrateTypes` (HLC, AuditEvent, Fingerprint256), `libs/MootProductIdentity` (OSLog subsystem), `libs/IntellectusLib` (telemetry floor) | `postgres-nio` ≥1.21, `swift-nio-ssl` ≥2.25 |
| Rust | `libs/SubstrateTypes/rust`, `libs/IntellectusLib/rust`, `libs/EstateEncryption/rust` | `rusqlite 0.31` (`bundled-sqlcipher-vendored-openssl`, `limits`), `postgres 0.19`, `postgres-native-tls`, `native-tls`, `aes-gcm =0.10.3`, `chrono`, `uuid`, `libc` (unix) |

**Consumed by** (manifests that name the package, measured 2026-10-13)

- **Kits:** LocusKit, SynapseKit, CorpusKit, QueueKit, ConvergenceKit,
  GeniusLocusKit, NeuronKit, CognitionKit, VaultKit, AriaMcpKit
- **Libs:** ObserverSink; EstateEncryption (Swift only, for the `SQLCipher`
  product)
- **Apple packages:** MootFoundationModelsKit, MootIntentKit
- **Apps:** mootx01, aria-mcp-server, moot-mgr, Mootx01-App
- **Tools:** estate-surgery, moot-pump
- **Examples:** SidecarDemo
- **Rust crates:** every kit listed above that has a Rust port, plus
  `CorpusKit/rust-providers`, `GeniusLocusKit/rust-migrations`,
  `apps/mootx01/rust`, `apps/moot-mgr/rust` and `ObserverSink/rust`

A public signature change reaches all of these. Run
`graft callers <symbol> --depth all` and `graft grep "<symbol>"` from the
worktree root before you change one. Any edit outside this directory is a
REQUEST to the owning lane.

## 7. Swift and Rust mapping

PERSISTENCEKIT_INTERFACE.md §7 is the authoritative concordance. The rules
behind it:

| Concern | Swift | Rust |
|---|---|---|
| Call shape | `async throws` | synchronous `StorageResult<T>` (the sanctioned async/sync seam) |
| Transactions | `transaction<T>(isolation:_:) -> T` | `transaction(isolation, block)` where the block returns `StorageResult<()>`; results come back through captured state |
| Observer stream | `AsyncStream<TableChange>` | `mpsc::Receiver<TableChange>` |
| Backend names | `SQLiteStorage`, `PostgreSQLStorage` | `SqliteStorage`, `PostgresStorage` |
| SQLite engine | vendored SQLCipher amalgamation using CommonCrypto | `rusqlite`, bundled SQLCipher with vendored OpenSSL |
| Mode-3 key | `KeychainKeyStore` (per-install key in the Keychain) | `ensure_install_key(estates_dir)` writing the `db.key` file |
| AEAD seam | `package` `AeadProvider` / `CryptoKitAeadProvider` | `pub` `AeadProvider` / `AesGcmAeadProvider`. The wire format `[nonce12][tag16][ct]` is the same in both ports, and each side can decrypt the other's output. |
| PostgreSQL TLS | NIOSSL inside `PostgreSQLPool` | `PostgresTlsMode`, `SslModeRank`, `effective_sslmode` (env var `ARIA_MCP_POSTGRES_TLS`; the DSN `sslmode` is never downgraded) |
| Free functions vs namespaces | `StorageReplicator`, `GCPin`, `SnapshotRegistryOps` (caseless enums) | free functions in `replication`, `gc_pin`, `snapshot_registry` |
| Blob dirt | `BlobDirtySet` | `BlobDirtyAccumulator` |
| Port-only | `ErasureLedgerEntry`, `ErasureOverlay`, `ErasureOverlayConfig` (Rust parity pending, NT-P3) | `DirtyKey`, `DirtyDrain` (internal in Swift), `InMemoryDatasetStore`, the TLS types |
| UUID text | written uppercase | written lowercase. This is by design (I-28): compare case-insensitively where needed, and never "fix" the case. |

A behaviour change lands in **both ports in the same change**, with a test in
each port that names the same contract. A behaviour covered in one port and
not the other is a conformance gap.

## 8. Validation commands

Run everything through `make` from the repository root. A bare `swift` or
`cargo` command bypasses the shared `cargo-target/` and creates stray build
trees. Where the fleet's `enforce-make.py` hook is installed, it refuses
those commands.

```bash
make test-one DIR=packages/kits/PersistenceKit          # Swift: every PersistenceKit test target
make test-one DIR=packages/kits/PersistenceKit/rust     # Rust: persistence-kit unit + integration tests
make test-changed BASE=<ref>                            # what a diff touched
make conformance                                        # Swift/Rust type-parity (lockstep) gate
```

- **Filter to one suite:** `SWIFT_TEST_ARGS="--filter <Suite>"` or
  `CARGO_TEST_ARGS="<name>"` on `make test-one`.
- **PostgreSQL suites skip unless a live server is set.**
  - Swift reads `POSTGRES_TEST_URL`.
  - Rust reads `PERSISTENCEKIT_PG_URL`.
  - Example:
    `POSTGRES_TEST_URL=postgres://postgres:test@localhost:5432/postgres make test-one DIR=packages/kits/PersistenceKit`.
  - A green run with neither set has **not** exercised PostgreSQL. Say so in
    the report.
- **Benchmarks:** the audit-cursor tests are scaled by `MOOT_AUDIT_BENCH_N`.
- **Count both ports.** The pass count at the end of a change must be at or
  above the count at the start. A green Swift suite says nothing about Rust.
- **Proving a fix:** restore the pre-fix version of the fixed file with
  `git show <pre-fix-sha>:<path> > <path>`, re-run the named test, watch it
  fail on the exact assertion, then `git checkout -- <path>`. Do not use a bare
  `git stash`: the stash stack is shared across worktrees and sessions.

## Known document drift (found 2026-10-13, not yet fixed)

These are findings for the lane. They are not rules.

1. Stale local docs.
   - `README.md` describes `VectorIndex`, sqlite-vec / `CSQLiteVec` and
     pgvector, gives a 31-test count, and uses bare `swift test`.
   - `README.md:55-56` calls per-record encryption "a deliberate choice
     against whole-file encryption (e.g. SQLCipher)", but mode 3 is SQLCipher
     whole-file encryption.
   - `rust/README.md` describes `VectorIndex` and sqlite-vec, names a
     `substrate-kit` crate at `../../SubstrateLib/rust`, and uses bare `cargo`.
   - `docs/INTERFACE_DOCTRINE.md` still names `VectorIndex` and pgvector.
2. SPEC §3 "Depends on" names SubstrateLib and postgres-nio. The manifests
   name SubstrateTypes rather than SubstrateLib. They also name
   MootProductIdentity, IntellectusLib, EstateEncryption (Rust only) and
   swift-nio-ssl.
3. SPEC I-14 and INTERFACE §1 say rusqlite is "bundled". It is
   `bundled-sqlcipher-vendored-openssl`.
4. SPEC §4 assigns **I-22** twice: the residency rule and the SQLite
   symlink refusal.
5. INTERFACE §7 places the Swift AEAD seam in `PersistenceKitSQLite`. It is
   `package`-scoped in core `Sources/PersistenceKit/RowCrypto.swift`.
   INTERFACE §2 also says the backend targets expose only their `*Storage`
   type, but `SQLiteShard` and `KeychainKeyStore` are public.
6. INTERFACE §5 gives bare `swift test` / `cargo test` commands rather than
   the make targets.
7. The two ports layer EstateEncryption differently. Swift `EstateEncryption`
   depends on PersistenceKit (for `SQLCipher`), while Rust `persistence-kit`
   depends on `estate-encryption`. This needs a ruling, not a quiet edit.
8. SPEC I-21 says a single shared validator seam and "no per-backend
   fork". Swift actually carries two copies of the same rule, one in the
   SQLite module and one in the PostgreSQL module.
   `PostgreSQLIdentifierValidator.swift:24-25` calls these, together with
   the Rust validator, "three single seams, one per module". A third Swift
   copy,
   `validateDatasetColumnIdentifier`, is its own implementation, where Rust's
   dataset validator delegates to the shared one.
9. INTERFACE §2 (around lines 547-549) says PostgreSQL inherits
   `featureGated("datasetStore")`. Both ports ship a PostgreSQL DatasetStore.
   SPEC §1 (line 45), §2 (line 104) and §5 (around line 1245) still say PostgreSQL
   is deferred to MX-TAB-2 or inherits the default.
10. SPEC §3 "Consumed by" names 6 kits. There are 10 kits, plus libs, apps
    and tools (see §6 here).
11. The SPEC changelog reuses the versions 1.22.0 to 1.29.0 with different
    dates and is out of order. This breaks VERSIONING.md §5.
12. INTERFACE says a FIPS provider "drops in by conforming to" `AeadProvider`.
    In Swift that protocol is `package`-scoped, so no outside package can
    conform to it. INTERFACE also says "OpenSSL FIPS on Rust", but the crate
    uses rusqlite's `bundled-sqlcipher-vendored-openssl`, and no FIPS build is
    shown.
13. SPEC I-12 (around line 521) and C-10 (around line 1453) give the cache
    sensitivity read as `(provenance >> 4) & 0x7`. The code in both ports
    reads `(provenance >> 30) & 0x3F`, and a Rust test
    (`caching_row_store_tests.rs`, `old_bit_position_treated_as_normal_admitted`)
    records the `>> 4` form as the old bug.
14. INTERFACE §1's "42 public types / 21 consumed" count (2026-06-03) and its
    file lists for both ports are out of date.
