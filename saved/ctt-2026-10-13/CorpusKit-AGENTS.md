---
version: v0.1
status: current
date: 2026-10-13
description: "Agent orientation for the CorpusKit lane: purpose, boundary, public surface, internal map, invariants, dependencies and consumers, Swift/Rust mapping, validation commands."
---

# CorpusKit — agent guide

Read this before changing anything under `packages/kits/CorpusKit/`. It is
the short map. The contracts are:

- Behaviour and invariants: `docs/reference/CORPUSKIT_SPEC.md` (repo root)
- API and Swift/Rust concordance: `docs/reference/CORPUSKIT_INTERFACE.md`
- Operational bitmap bits: `docs/BITMAP_LAYOUT.md` (this kit)
- Usage rules for downstream code: `docs/INTERFACE_DOCTRINE.md` (this kit)

When this file and the SPEC disagree, the SPEC wins and this file is the
defect. When the SPEC and the code disagree, that is a finding to report,
not something to settle silently (see "Known drift" below).

## 1. Purpose

CorpusKit is the RAG database and derived retrieval engine of the substrate.
It builds a BM25 inverted index and model-tagged vector lanes over a content
source, fuses the lanes with Reciprocal Rank Fusion, and returns the
canonical content ID the source owns.

Two operating modes share one engine (`CorpusContentEngine`):

- **Standalone.** CorpusKit owns canonical documents through
  `CorpusDocumentStore` (`CorpusContentStore`). A complete, independently
  usable RAG database. May opt into token-window passages.
- **Attached.** GeniusLocusKit injects a LocusKit-backed
  `CorpusContentSource`. LocusKit's Drawer is the only content owner;
  CorpusKit stores derived state only (BM25, vectors, provider basis/counts,
  coverage, index-state checkpoints) and rejects direct content mutation.

The 1.0 `Corpus` actor with `Chunk`/`Chunker`/`BundleStore`/`HybridRecall`
remains as the standalone compatibility surface. It does not define identity
in a GeniusLocusKit composition.

The kit also owns the encoder contract for span rerank and cross-encoder
pair scoring (`Encoder/`), and the Neural Engine placement rule for those
encoders.

## 2. Boundary

**This lane writes only under `packages/kits/CorpusKit/`.** That includes
`Sources/`, `Tests/`, `rust/`, `rust-providers/`, `docs/`, `Package.swift`,
`rust/Cargo.toml`, `rust-providers/Cargo.toml`, `README.md`, this file.

Outside the walls, and therefore a REQUEST on the lane channel naming the
owning lane:

- `docs/reference/CORPUSKIT_SPEC.md` and `CORPUSKIT_INTERFACE.md` live at
  the repo root, not in this kit. A new or changed public symbol obliges an
  edit there (front-matter version bump plus changelog, per
  `VERSIONING.md`), so every interface change here needs that request.
- Any consumer edit (GeniusLocusKit, AriaMcpKit, VaultKit, CognitionKit,
  FactExtractionKit, apps) that a CorpusKit change forces.
- The root `Makefile`, `scripts/moot-test`, shared libs under
  `packages/libs/`.

What CorpusKit does **not** own (SPEC § 2):

| Concern | Owner |
|---|---|
| Embedding storage, ANN/HNSW, `VectorStore`, `EmbeddingProvider` protocol, `LaneTag` | SynapseKit |
| `Storage` backends, schema declarations, append-only triggers | PersistenceKit |
| Sync engines and conflict execution (CorpusKit only declares a `SyncManifest`) | ConvergenceKit |
| Drawers, KG facts, audit, tunnels | LocusKit |
| The Drawer → `CorpusContentSource` adapter, N-estate composition, verbs | GeniusLocusKit |
| Durable queue mechanics (CorpusKit mounts and drains its own queue) | QueueKit |
| FNV, SHA-256, FloatSimHash, float-vector ops | SubstrateTypes / SubstrateKernel / SubstrateML |

CorpusKit never imports LocusKit (SPEC I-17).

## 3. Public surface

Products (Swift) and crates (Rust):

| Swift product | Rust crate (lib) | What it carries |
|---|---|---|
| `CorpusKit` | `corpus-kit` (`corpus_kit`) | Engine, content contracts, stores, BM25/inverted index, fusion, tokenizer protocol, encoder contracts, legacy `Corpus` surface. No model weights. |
| `CorpusKitProviders` | `corpus-kit-providers` (`corpus_kit_providers`) | Concrete providers and tokenizers, scoped LSA, wing/room stores, model directory resolver, encoder factories and inference (Core AI on Swift; ONNX Runtime or candle on Rust). |
| `CorpusKitWholeRecordDense` | (in `corpus_kit`: `corpus/float_lane.rs`, `content_engine/float_lane.rs`) | Whole-record float query surface as `package` extensions of `Corpus` and `CorpusContentEngine`, plus `FloatLaneOutcome`. |

Main entry points, by use:

- **Canonical engine:** `CorpusContentEngine` (Swift actor,
  `Sources/CorpusKit/CorpusContentEngine.swift`; Rust
  `rust/src/content_engine.rs`). Standalone construction, `ingest`,
  `indexContent*`, `applySourceChanges`, `rebuildFromSource`, `recall` →
  `[CorpusContentHit]`, `reindexKeywords` → `KeywordReindexReport`,
  `ingestBlockedOwed`, `reconcileConfiguredProviders`, per-signal dense
  nearest/farthest reads (scoped `within:` variants).
- **Content values and contracts** (`CorpusContent.swift` / `content.rs`):
  `CorpusContentID`, `CorpusContentDigest`, `CorpusContentRecord`
  (`lexicalIndexText`), `CorpusChangeCursor`, `CorpusContentChange`,
  `CorpusContentChangeBatch`, `CorpusContentSource`, `CorpusContentStore`,
  `CorpusIndexUnitPolicy`, `CorpusEvidence`, `CorpusOperatingMode`.
- **Legacy standalone:** `Corpus` (`CorpusKit.swift` / `corpus.rs`),
  `EmbeddingModel` (Rust `EmbeddingModelConfig`), `Chunk`, `ScoredChunk`,
  `Chunker`, `ChunkerConfiguration`, `BM25Index`, `BM25Parameters`,
  `BundleStore`, `HybridRecall`, `HybridRecallConfiguration`,
  `RemovedSourceStore`, `CorpusKitSync`.
- **Sparse engine** (`Engine/` / `engine/`): `BM25Weighting`,
  `ImpactPosting`, `SparseHit`, `FusedHit`, `InvertedIndex` (WAND /
  block-max WAND), `InvertedIndexStore`, `Fusion` (Rust `fuse`,
  `fuse_scored`), `LaneTag` (re-export of SynapseKit's).
- **Provider state:** `BasisStore`, `PersistedBasis`,
  `CorpusProviderCountsStore`, `TrainableEmbeddingBasis`,
  `RetrainingBudget`/`RetrainingOutcome`, `TrainingPathDecision`,
  `CorpusPathReason`, scoped identity (`ScopedModelID`, `ProviderScope`,
  `SignalSpace`), centroids (`IncrementalCentroid`, `ContainerCentroid`).
- **Encoders** (`Encoder/` / `encoder/`): `SpanEncoder`, `Spanner`,
  `PairScorer`, `RerankDirective`, `CrossEncoderProfile`, `EncoderModelSpec`,
  `ComputePlacement`; factories `SpanEncoderFactory`, `PairScorerFactory` in
  the providers target; `CoreAIEngineGuard`, `CoreAICompiledCache` (Swift),
  `engine_refusal`, `onnx_graph_set` (Rust).
- **Providers:** `CorpusEnsemble.defaultEnsemble()` / `default_ensemble()`,
  `RandomIndexingProvider`, `LsaProvider`, `ScopedLSAIndex`,
  `WingLexiconStore`, `RoomTopicStore`, `MiniLMTextProvider`,
  `DeterministicTokenizer`, `BasisWriter`/`BasisReader`,
  `ModelDirectoryResolver`, `EncoderModelSeed`.
- **Errors:** `CorpusKitError` (Rust also `CorpusKitResult<T>`).

Symbols prefixed `_test…`/`_arm…` and Rust `test-seams` /
`canonical-test-seams` surfaces are test seams, not product API.

## 4. Internal map

```
Sources/CorpusKit/
  CorpusContent.swift            content IDs, records, source/store protocols, policy
  CorpusContentEngine.swift      the shared standalone/attached engine
  CorpusContentEngineQueue.swift encode-stream drain of ContentIndexJob refs
  CorpusDocumentStore.swift      standalone canonical documents
  CorpusIndexStateStore.swift    per-ID revision/digest/cursor/version checkpoints
  CorpusIndexStateOperational.swift  operational_bitmap accessors (BITMAP_LAYOUT.md)
  CorpusIndexConfigurationStore.swift  passage-policy authority row
  CorpusProvider{Configuration,Counts,Coverage}Store.swift  provider attestation, counts, coverage
  CorpusReindexLatch.swift       reindex latch / dedupe
  CorpusSchemaProfile.swift      standalone vs attached schema declarations
  BasisStore.swift, BasisBlobFrame.swift, TrainableEmbeddingBasis.swift
  ScopedSignalIdentity.swift, ScopedCentroids.swift, SubSpanScoring.swift
  SSCFacts.swift                 lexical supplement indexed with the record text
  ArcticSpanReader.swift
  CorpusKit.swift, CorpusIngestQueue.swift   legacy Corpus actor + its ingest pipeline
  Chunk.swift, Chunker.swift, BundleStore.swift, BM25Index.swift,
  HybridRecall.swift, RemovedSourceStore.swift, SyncManifest.swift  legacy surface
  Tokenizer.swift, CorpusKitError.swift
  Engine/                        BM25Weighting, InvertedIndex(+Store), Fusion, SparseTypes
  Encoder/                       span/pair encoder contracts, ComputePlacement, Spanner
Sources/CorpusKitProviders/      providers, tokenizers, scoped LSA, wing/room stores,
  Encoder/                       Core AI span/pair inference, factories, WordPiece
Sources/CorpusKitWholeRecordDense/  float lane extensions + FloatLaneOutcome
Tests/CorpusKitTests/            core + providers suites (Swift Testing)
Tests/CorpusKitWholeRecordDenseTests/
Tests/SharedVectors/             cross-port canonical vectors (Rust reads the same files)
Tests/Fixtures/encoder-models/   resolver fixture (placeholder model dir, vocab)
rust/src/                        corpus-kit; file-per-concept twin of Sources/CorpusKit
rust/tests/                      integration suites; common/ holds shared helpers
rust-providers/src/              corpus-kit-providers; onnx_* and candle_* are feature-gated
rust-providers/tests/
```

Compile switches:

| Switch | Swift | Rust | Default |
|---|---|---|---|
| Standalone passages | trait `StandalonePassages` → `CORPUSKIT_STANDALONE_PASSAGES` | feature `standalone-passages` | off; never on in GLK/MOOTx01 builds (I-18) |
| Apple NL encoders | trait `AppleEncoders` → `APPLE_ENCODERS` | none (Swift-only) | off |
| ONNX encoder runtime | n/a (Core AI) | providers feature `onnx` | off in kit tests; product enables via GLK |
| Candle runtime | n/a | providers feature `candle` | on in this crate's moot-test features |
| Test seams | `_test…` methods | `test-seams`, `canonical-test-seams` | test builds only |

## 5. Invariants

The full list is SPEC § 4 (I-1 … I-22). The ones a change here most often
breaks:

- **I-4 no cross-model comparison.** Every vector is tagged with
  `(modelID, modelVersion)`; a kNN pass filters to one model. Rows from
  different model IDs are never compared.
- **I-7 cross-port parity.** Swift and Rust produce byte-identical
  canonical results, BM25 rankings and RRF fusion on every shared vector.
  Neither port leads. A behaviour in one port is not done until it is in
  the other with the same test.
- **I-8 provider separation.** The core target ships no concrete provider
  and no model runtime.
- **I-9 one basis per provider key.** `corpus_provider_basis` holds at most
  one row per `(model_id, model_version)`; retrain upserts in place.
- **I-16 canonical identity.** BM25 postings, vector rows, provider state,
  checkpoints, deletion and results all resolve to `CorpusContentID`. A
  passage ID never becomes a public result ID.
- **I-17 single owner when attached.** No copied Drawer text in CorpusKit
  tables; no LocusKit import.
- **I-18 chunking dark in GLK.** Whole-content only; passage code absent
  from that build.
- **I-21 provider reconciliation.** Provider add/remove is lifecycle, not
  schema migration: compare attestation, release retired claims, backfill
  added slots, write the attestation last.
- **I-22 dataset handles are not prose.** `.dataset` Drawers get no BM25
  document and no CorpusKit vector.
- **Revision-aware queue.** A stale upsert never advances the checkpoint;
  terminal success is recorded only after the index write commits; a busy
  store releases the job without spending its attempts; three failures
  block the job (INTERFACE § 1.1 "Queued indexing").
- **Ownership-scoped teardown.** `destroyRecallIndex` and migration delete
  only CorpusKit-owned rows; never a store-wide vector delete (SPEC § 10).

House rules that apply with particular force here:

- No `Bool` stored on any persisted row; booleans are bits in
  `operational_bitmap` (`docs/BITMAP_LAYOUT.md`). Bits 0–2 and 4–15 are
  assigned, bit 3 is reserved for passages, 16–63 are growth reserve. Swift
  and Rust bit constants change together.
- Dates are ISO8601 TEXT. Pass `now` (Rust `now_millis`) in; never read the
  clock inside the engine.
- Every new public symbol needs a doc comment and an entry in both reference
  documents.

## 6. Dependencies and consumers

**Depends on** (same set in both ports unless noted):
SubstrateTypes, SubstrateLib, SubstrateKernel, SubstrateML, EngramLib,
EideticLib, LatticeLib (providers), IntellectusLib (telemetry; off by
default), MootProductIdentity, PersistenceKit (+ InMemory and SQLite
backends in Swift), ConvergenceKit, SynapseKit, QueueKit. External: Swift
`swift-crypto`; Rust `uuid`, `serde`, `serde_json`, `rusqlite` (bundled),
`sha2`, and optional `ort`, `half`, `tokenizers`, `candle-*` behind
features. Adding any in-repo dependency is a Blast Radius MUST_UPDATE item;
a new external dependency needs explicit approval.

**Consumed by** (from the package manifests, 2026-10-13):

| Consumer | Swift products | Rust crates |
|---|---|---|
| GeniusLocusKit | CorpusKit, CorpusKitProviders, CorpusKitWholeRecordDense | corpus-kit, corpus-kit-providers (+ `test-seams` in dev-deps); also `rust-migrations` |
| AriaMcpKit | CorpusKit, CorpusKitProviders | corpus-kit, corpus-kit-providers |
| VaultKit | CorpusKit | corpus-kit |
| CognitionKit | — | corpus-kit, corpus-kit-providers |
| FactExtractionKit | CorpusKitProviders | — |
| apps/mootx01 | CorpusKit, CorpusKitProviders | — |
| apps/aria-mcp-server | CorpusKit, CorpusKitProviders | — |

A change to any public symbol is chased into every consumer above in the
same mission, through the owning lane.

## 7. Swift and Rust mapping

The authoritative table is INTERFACE § 9. The idiom rules:

- Swift `actor` ↔ Rust struct with interior locking or `&mut self`
  mutators; Swift `async throws` ↔ Rust synchronous
  `CorpusKitResult<T>`.
- Swift caseless-enum namespaces (`Chunker`, `HybridRecall`, `Fusion`,
  `BM25Weighting`, `CorpusKitSync`) ↔ Rust free functions or unit structs.
- Swift `Date now` ↔ Rust `now_millis: i64`; some Rust paths take no
  timestamp where nothing is written (e.g. `reindex_keywords`).
- Swift `UUID`/`Int`/`[String:String]` ↔ Rust `Uuid`/`usize`/`BTreeMap`.
- UUID string case differs by port by design (Swift upper, Rust lower);
  compare case-insensitively.
- File pairing is one-to-one and named by concept:
  `CorpusContentEngine.swift` ↔ `content_engine.rs`,
  `CorpusIndexStateOperational.swift` ↔ `index_state_operational.rs`,
  `CorpusDocumentStore.swift` ↔ `document_store.rs`, `Engine/X.swift` ↔
  `engine/x.rs`, `Encoder/X.swift` ↔ `encoder/x.rs`.
- Encoder inference differs by platform, not by contract: Swift runs Core
  AI under `CoreAIEngineGuard`; Rust runs ONNX Runtime (`onnx` feature,
  Core ML provider on macOS) or candle (`candle` feature). Placement
  starts at the requested unit and falls back neural-engine → gpu → cpu
  with a report (SPEC "The Neural Engine rule").
- Swift-only by design: Apple NL providers (`AppleEncoders`),
  `CoreAICompiledCache`.

Conformance lives in `Tests/SharedVectors/` (read by both ports) plus the
paired suites named in INTERFACE § 6 and § 9.

## 8. Validation commands

Build and test only through `make`, from the repo root
(`/Users/bob/devlop/ctt/CorpusKit`). Bare `swift`/`cargo` is refused by the
`enforce-make.py` hook and builds into stray trees.

```sh
make test-one DIR=packages/kits/CorpusKit                 # Swift: both test targets
make test-one DIR=packages/kits/CorpusKit/rust            # Rust core crate
make test-one DIR=packages/kits/CorpusKit/rust-providers  # Rust providers (candle + test-seams injected)
make test-one-no-features DIR=packages/kits/CorpusKit/rust-providers   # as consumers build it
make build-one DIR=packages/kits/CorpusKit
make test-changed BASE=ctt/exchange                       # everything the diff touched
make conformance                                          # Swift/Rust type-parity gate
```

Filtering: `SWIFT_TEST_ARGS="--filter Name"`,
`CARGO_TEST_ARGS="--test file test_name"`; no inner quotes. A filter that
runs zero tests fails.

Optional-build suites go through the same target with the flag in the args
variable: `SWIFT_TEST_ARGS="--traits StandalonePassages"` and
`CARGO_TEST_ARGS="--features standalone-passages"` (likewise `AppleEncoders`).

Graph before text: `graft build packages/kits/CorpusKit`, then
`graft ask`, `graft callers <sym> --depth all`, `graft grep "<literal>"`.
The `graft/` directory is a local, git-ignored cache.

A change is validated when both ports pass at or above their baseline
count, and any behaviour change has a test that fails against the pre-fix
commit in each port.

## 9. Known drift (found 2026-10-13, not yet fixed)

Recorded so the next agent does not trust these sources on these points:

- `README.md` and SPEC/INTERFACE describe the default ensemble as Random
  Indexing, PPMI, LSA, NMF and FDC. The code ships Random Indexing only
  (`DefaultEnsemble.swift`, `rust-providers/src/default_ensemble.rs`); LSA
  is delegated to wing scope (`ScopedLSAIndex`, `WingLexiconStore`). No
  `PpmiProvider`, `NmfProvider` or `FDCProvider` exists in this kit.
- SPEC § 1/§ 3 and INTERFACE § 1/§ 9 list `MPNetTextProvider` and
  `EmbeddingGemmaProvider` and the files `MPNetTextProvider.swift`,
  `EmbeddingGemmaProvider.swift`, `FdcProvider.swift`, `PpmiProvider.swift`,
  `NmfProvider.swift`; none exist. A Rust test comment calls those providers
  retired. INTERFACE § 1 also lists ten Rust core files where `lib.rs` now
  declares about thirty modules.
- INTERFACE § 1 calls `CorpusKitWholeRecordDense` a "WholeRecordDense trait";
  in `Package.swift` it is a separate library target, not a trait. SPEC
  I-21 names a Rust `whole-record-dense` feature that `rust/Cargo.toml` does
  not declare.
- `README.md` "Building and testing", `rust/README.md` and
  `rust-providers/README.md` give bare `swift`/`cargo` commands, and the
  two Rust READMEs describe a v1.0 state (crate names `rag-kit`, no ONNX,
  `DeterministicTokenizer` only) that no longer matches the crates.
