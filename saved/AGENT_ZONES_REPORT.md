# Agent Zones for MOOTx01

Comprehensive design report for progressive discovery and component ownership

**Prepared for:** Bob  
**Date:** 2026-10-13  
**Disposition:** Design proposal for evaluation; no ownership hierarchy has been activated.  
**Repository snapshot:** `codex/agent-zones` at `15539e554b48afd6a7f1f7f4ab286014f4dbbe2e`  
**Worktree:** `/Users/bob/devlop/mootx01-ee-AgentZones`

## Purpose and recommendation

MOOTx01 needs a way for coding agents to understand a complicated component thoroughly while coordinating changes across a much larger system. The proposed approach is to establish durable ownership guides at repository, category, and component levels. A repository orchestrator understands the overall organization; Kit, library, and application coordinators understand their portfolios; individual component owners understand the behavior and implementation of their assigned component.

This is a sound architectural approach when the ownership boundaries correspond to coherent responsibilities. Its central requirement is that a component owner reads the complete interface and behavior contract before changing the component. The owner then reads the relevant implementation, tests, and consumer contracts for the task.

The target is to hold the component's entire behavioral model in context, with enough implementation detail to make the requested change correctly. Loading every source file is neither necessary for every change nor a reliable substitute for understanding the contract.

The expected benefits are better local understanding, fewer missed cross-component effects, and less repeated repository exploration. Those are hypotheses to qualify with a pilot. A hierarchy of Markdown files alone does not establish improved correctness, reduced token use, or effective delegation.

## The problem being solved

A large repository creates several competing demands on a coding agent. It must understand a local implementation deeply, remember the system's constraints, identify effects outside the immediate file, and preserve enough context to complete and verify the work. Requiring one agent to absorb the entire repository makes these demands compete within the same context window.

Local edits are especially vulnerable to missing behavioral assumptions. A method may compile after a change while its callers still assume different ordering, retry behavior, visibility, ownership, or persistence semantics. Public signatures capture only part of that contract.

The ownership model distributes these responsibilities. Component owners perform detailed local reasoning. Coordinators discover and reconcile interactions between components. The repository orchestrator retains responsibility for the resulting system behavior and the completeness of the overall change.

Expertise must be reproducible. The repository should contain enough accurate guidance for a new agent to reconstruct a component's behavior without inheriting a long conversation from an earlier worker.

## Current repository foundation

The inspected snapshot has the following immediate directory boundaries. These counts describe directories, not independently audited architectural units.

| Area | Directories | Proposed responsibility |
|---|---:|---|
| `packages/kits/` | 13 | Kit coordination and individual Kit ownership |
| `packages/libs/` | 15 | Library coordination and individual library ownership |
| `packages/apple/` | 2 | Apple integration coordination and package ownership |
| `apps/` | 9 | Application and client integration ownership |

The [package map](../../packages/PACKAGES.md) already describes responsibilities and layering. The [Kit interface design](../concepts/KIT_INTERFACE_DESIGN.md) provides an existing cross-component contract reference. These are useful foundations, but each new owner guide must verify its claims against the relevant specifications and implementation.

Existing local guidance includes `AGENTS.md` files for SubstrateTypes, SubstrateKernel, SubstrateML, SubstrateLib, and the math speed-test application. The benchmark and documentation trees also contain scoped guides. These should be reconciled and extended rather than overwritten with generic templates.

The root [Claude instructions](../../CLAUDE-EE.md) currently identify the reader as the factory worker Bilby and contain dispatch, completion-report, and signal procedures. A general repository orchestrator cannot inherit that identity unconditionally. Repository-wide expectations and role-specific factory procedures need separate entry points or explicit activation conditions.

The [Rust workspace](../../Cargo.toml) spans Kits, libraries, and applications. CorpusKit illustrates why ownership must cover more than one source directory: its [Swift manifest](../../packages/kits/CorpusKit/Package.swift) and [Rust manifest](../../packages/kits/CorpusKit/rust/Cargo.toml) describe core behavior, provider boundaries, dependencies, and optional capabilities. An owner needs to understand the configurations relevant to the product as well as the component's other supported configurations.

No `.codegraph/` directory was present at the root of this worktree when inspected. Its use remains conditional on an existing index; creating one is a separate decision.

## Ownership hierarchy

The proposed discovery tree follows the existing source organization:

```text
AGENTS.md                              Repository map and orchestration rules
packages/
  kits/AGENTS.md                       Kit coordinator and child routing
    CorpusKit/AGENTS.md                CorpusKit owner orientation
    GeniusLocusKit/AGENTS.md           GeniusLocusKit owner orientation
    ...each remaining Kit...
  libs/AGENTS.md                       Library coordinator and child routing
    SubstrateTypes/AGENTS.md           SubstrateTypes owner orientation
    ...each remaining library...
  apple/AGENTS.md                      Apple integration coordination
    ...each Apple package...
apps/AGENTS.md                         Application coordinator and child routing
  ...each application...
```

The root routing map must also account for benchmarks, tools, scripts, distribution, publication, and documentation. Their contracts can be affected even when a task starts in a Kit. An unclassified path remains the repository orchestrator's responsibility until an explicit owner is assigned.

An additional `packages/` coordinator is optional. Add it only if coordination among Kits, libraries, and Apple packages warrants another level. Directory depth alone should not create management layers.

| Role | Knowledge held | Authority and responsibility | Expected output |
|---|---|---|---|
| Repository orchestrator | Product architecture, domain map, shared constraints, integration paths | Decompose work, resolve cross-category conflicts, account for unowned surfaces, accept integrated results within the user's scope | Assignments, consolidated impact assessment, integration evidence |
| Category coordinator | Child responsibilities, dependency relationships, shared conventions | Route tasks, identify affected owners, reconcile reports, manage overlaps | Bounded assignments and category impact findings |
| Component owner | Complete public behavior, internal map, invariants, local tests, consumer assumptions | Investigate the component and edit its assigned paths; identify external changes for their owners | Evidence-backed impact report, implementation, validation, guide updates |
| Subsystem specialist when needed | A bounded internal mechanism and its parent contract | Carry out a narrow assignment under the component owner | Local findings or changes with explicit integration requirements |

Shared instructions should apply to every descendant without assigning every descendant the coordinator's identity. A category guide should distinguish its routing reference from the duties activated when an agent is assigned the coordinator role. The leaf owner must not accidentally become three coordinators because it reads three ancestor files.

Ownership means accountability for a contract. It does not grant unrestricted filesystem access or authority to expand the user's task.

## Durable knowledge and running agents

Three distinct elements are needed:

1. **Ownership guides** define responsibilities, boundaries, reading order, and coordination rules.
2. **Component knowledge** explains behavior, architecture, invariants, dependencies, and validation through maintained specifications and source references.
3. **Execution machinery** starts agents, supplies assignments and context, collects results, and controls concurrent work.

`AGENTS.md` and `CLAUDE.md` are instruction entry points. They do not themselves create a persistent worker, enforce a write boundary, schedule a team, or prove that a model remembers a previous session.

A stable role can be fulfilled by different agent sessions. Durable expertise lives in reviewed repository material, while a session reconstructs and checks the knowledge needed for its assignment. Conversation history can help continuity, but should not be the only location of a critical decision.

For Codex, official guidance describes automatic discovery along the path from the repository root to the starting directory, with a default combined project-instruction limit of 32 KiB. Therefore the delegation procedure should explicitly identify required guides and verify that the worker has loaded them. Starting an orchestrator at the root should not be treated as loading every descendant guide. These are documented discovery rules, not a guarantee about every client or delegation mechanism. [Official AGENTS.md guidance](https://learn.chatgpt.com/docs/agent-configuration/agents-md).

The same ownership content should serve both Codex and Claude. Prefer one canonical guide per component and a thin entry point for the other client. Validate the actual loading mechanism in each intended client before relying on imports, links, or symlinks. Preserve existing instructions until their replacements have been reconciled.

## Progressive discovery and context design

Progressive discovery controls how much detail each role loads and when it loads it.

| Level | Required knowledge | Deeper reading when needed |
|---|---|---|
| Repository | Architecture overview, ownership index, global invariants, routing rules | Affected category summaries and shared contracts |
| Category | Child purposes, boundaries, dependency directions, escalation triggers | Relevant child guides and impact reports |
| Component | Entire component behavior contract, architecture map, local invariants | Task-specific source, tests, consumer assumptions, relevant dependency contracts |
| Subsystem | Parent contract and assigned internal behavior | Detailed local implementation and failure paths |

A coordinator should receive findings with source references rather than the worker's entire exploration transcript. A worker should receive a compact assignment, relevant decisions, and its reading path rather than every conversation held by the orchestrator.

If the runtime cannot start a worker with a fresh context, the pilot must account for inherited context. It must not claim isolation or context savings merely because separate agent names were used.

Do not set an arbitrary universal token target before measuring the real components. Measure the required orientation material, task-specific source, inherited context, and returned reports separately. Leave sufficient room for reasoning, tools, implementation, and verification.

When a component contract becomes too large to retain usefully, first remove duplication and separate historical material. If the remaining behavioral surface is still too broad, introduce coherent subsystem ownership while retaining a Kit owner who understands the complete public contract and cross-subsystem interactions.

## Required orientation before editing

The proposed component-owner procedure is:

1. Confirm the assigned repository, worktree, revision, role, write scope, and existing changes.
2. Read applicable ancestor guidance and the local ownership guide.
3. Read the component's complete interface and behavior specification, including applicable amendments and configuration differences.
4. Read the internal architecture map and critical invariants.
5. Trace the requested behavior through current implementation and tests, including failure and recovery paths.
6. Inspect relevant consumer assumptions and dependency contracts.
7. Produce a concise readiness and impact statement before editing.

Reading acknowledgment is insufficient. The readiness statement should demonstrate understanding through the requested change:

> This change alters when an ingest operation becomes visible to readers. These entry points and this persisted state transition are affected. Retry and cancellation guarantees must remain unchanged. These consumer assumptions need review, and these tests establish the required behavior.

This example is illustrative; it is not a finding about the current ingest implementation.

For repeat work in the same session, an owner may reuse orientation that remains valid at the same revision, checking intervening changes and rereading affected contracts. A fresh session must reconstruct the necessary understanding. Agents must report missing, contradictory, or oversized orientation material instead of claiming comprehensive understanding after a partial read.

## What a complete component contract contains

An interface specification must explain observable behavior as well as API shape.

| Contract area | Questions the owner must answer |
|---|---|
| Purpose and boundary | What responsibility does the component own? What belongs elsewhere? |
| Public operations | What operations exist, with which inputs, outputs, defaults, and preconditions? |
| State and lifecycle | How is it created, opened, initialized, drained, closed, or recovered? Which transitions are legal? |
| Side effects | What changes in memory, storage, queues, files, or externally observable state? |
| Failure semantics | Which errors occur? What remains changed after failure? Which operations can be retried safely? |
| Concurrency | What is serialized, atomic, thread-safe, reentrant, cancellable, or eventually visible? |
| Ordering and determinism | Which ordering, tie-breaking, identity, or byte-level guarantees are required? |
| Persistence | What is durable? What are the schema, migration, transaction, and recovery contracts? |
| Resources | Who owns handles, tasks, buffers, models, caches, and their cleanup? |
| Security and privacy | What authorization, isolation, sensitive-data, and trust-boundary guarantees apply? |
| Compatibility | What must remain compatible across callers, versions, ports, and stored data? |
| Configuration | Which features, providers, platforms, and build flags change behavior? |
| Validation | Which tests, fixtures, and integration scenarios establish the guarantees? |

A component can mark an area inapplicable with a reason. It should not invent guarantees to fill a template. Performance expectations must distinguish measured baselines, intended targets, and contractual limits.

## Component guide structure

The owner guide is a concise entry point to the existing knowledge, not a second copy of the full specification. A consistent structure makes every owner easier to initialize:

```text
Component name and responsibility
Assigned role and exact ownership boundary
Required reading in order
Public surface and behavior overview
Internal execution map and critical source entry points
Invariants and known failure modes
Dependencies and consumers to consult
Swift and Rust mapping and platform exceptions
Change triggers that require other owners
Validation commands and configuration prerequisites
Knowledge maintenance and verification provenance
```

Use exact paths and symbols for navigation. Describe why a file matters so a rename does not destroy the reader's conceptual map. Treat caller lists as a starting index that must be refreshed for the proposed change, not as proof of exhaustive impact coverage.

Keep historical investigations and task logs outside the orientation guide. Link only decisions and evidence that still constrain current behavior. Stable specifications should remain canonical; guide updates should not silently redefine them.

## Delegation and blast-radius assessment

Each assignment should specify the task, behavior to preserve, starting revision, writable paths, relevant contract references, acceptance criteria, coordination contacts, and expected result format. A read-only assessment should say so explicitly; an implementation assignment should state which changes are authorized.

The recommended workflow is:

1. **Route.** The orchestrator identifies the likely component owner and relevant category coordinator.
2. **Orient.** The owner completes the required reading and verifies the source state.
3. **Trace.** The owner identifies changed symbols, behavior, persisted formats, configuration, and observable effects.
4. **Consult.** Potentially affected owners inspect their own consumers and return evidence.
5. **Reconcile.** The coordinator resolves discrepancies, assigns each required edit, and defines integration acceptance.
6. **Implement.** Owners make bounded changes without overlapping writes.
7. **Validate.** Owners establish local correctness; the coordinator checks cross-component behavior and required parity.
8. **Close.** The team records results, unresolved risks, and any necessary knowledge updates.

Impact discovery continues until every identified affected contract has a disposition and an accountable owner. If a consulted owner discovers another affected component, the coordinator extends the assessment. Depth in the directory tree is not an impact boundary.

Use code navigation and repository searches appropriate to the checkout. Where a CodeGraph index exists, follow the repository rule to consult it first. In all cases, inspect evidence for dynamic dispatch, registrations, serialized names, schema usage, scripts, and configuration. A dependency graph or symbol search alone cannot prove behavioral completeness.

### Impact report contract

| Field | Required content |
|---|---|
| Identity | Task, owner, component, revision, and inspected diff or proposed behavior |
| Behavioral change | Observable before and after behavior, including failures and side effects |
| Local impact | Exact files, symbols, tests, state transitions, and invariants affected |
| Boundary impact | Consumers, dependency assumptions, wire formats, schemas, generated or published surfaces |
| Port impact | Swift and Rust work, fixtures, configurations, and justified platform exceptions |
| Disposition | Must update, unaffected with evidence, or unresolved and requiring coordination |
| Validation | Acceptance cases, commands, prerequisites, and integration ownership |
| Uncertainty | Missing evidence, untraced paths, disputed assumptions, and residual risks |

An unaffected finding must identify the examined contract and why it remains valid. No search hits alone do not establish no impact. Findings tied to an earlier revision must be reconsidered when relevant source changes.

For a small internal change, this can be a short structured response. A cross-component migration merits a durable report. Avoid turning every trivial edit into a large reporting exercise.

### Illustrative coordination case

Suppose a proposed CorpusKit change alters the timing or shape of content visibility. The CorpusKit owner assesses its public guarantees and implementation. The Kit coordinator identifies consumers and asks their owners to examine the affected assumptions. A persistence contract change brings in PersistenceKit; a shared type change brings in the library coordinator and that type's owner; an externally visible response change brings in the relevant application owner.

These participants are discovered from the actual change and call paths. They are not a mandatory fixed roster for every CorpusKit task. The coordinator combines their acceptance cases so local success cannot conceal an incompatible integrated result.

## Swift and Rust ownership

One component owner should remain accountable for the component's shared behavior across Swift and Rust. Language specialists can perform implementation work, but the owner must reconcile their results against the same contract.

For each relevant change, identify both implementations, shared fixtures, serialization rules, feature flags, error semantics, and integration consumers. Classify intentional platform-only behavior explicitly. For example, a documented Apple-specific provider is different from a missing Rust implementation of a shared capability.

Passing tests in both languages does not by itself establish parity if they exercise different inputs or expectations. Use comparable contract cases and shared vectors where appropriate. Keep implementation completeness, build success, test success, parity evidence, and release readiness as separate states.

## Boundaries and concurrent work

Owners need permission to inspect relevant callers and dependency contracts while preserving explicit edit boundaries. An owner who can only read its own directory cannot reliably assess cross-component impact.

The delegation mechanism should record the exact worktree and writable paths. Assign shared files such as workspace manifests, lockfiles, registries, and cross-component specifications to one responsible worker for a given change. Coordinate edits to these files rather than allowing multiple owners to race.

Markdown instructions provide behavioral guidance, not access enforcement. Where the execution environment supports it, use scoped permissions or isolated worktrees to strengthen write boundaries. Review actual diffs against assignments regardless of the mechanism.

Separate worktrees also require a shared baseline and an explicit integration sequence. If agents share one checkout, file ownership and serialization of overlapping edits become particularly important. Preserve unrelated dirty work in either arrangement.

Coordinators should not automatically spawn every owner. Activate the smallest team that covers the affected contracts, within available concurrency and nesting limits. The logical hierarchy can be implemented with direct worker delegation when the runtime does not support nested coordinators.

## Keeping knowledge accurate

Documentation drift is a primary failure mode of this proposal. An authoritative-looking guide can cause repeated mistakes if it no longer matches the component.

A change should update the relevant guide or specification when it alters public behavior, ownership, architecture entry points, required reading, dependencies, supported configurations, or validation procedures. Routine internal edits need no ceremonial guide revision when those facts remain unchanged.

Record verification provenance where useful: the revision examined, relevant source and test references, and known gaps. A verification date alone does not establish correctness. Generated inventories can check paths, package manifests, and reference existence; they cannot establish the semantic truth of a behavioral contract.

When specifications and code disagree, describe the disagreement before deciding what to change. Code establishes what currently executes; an approved specification establishes the intended obligation. An owner must not silently weaken the specification to match a defect or describe an unimplemented requirement as shipped behavior.

Fresh-session orientation checks provide a practical maintenance test: can a new worker find the right source, explain the contract, identify a seeded impact, and expose an intentional documentation mismatch?

## Risks and mitigations

| Risk | Consequence | Proposed mitigation |
|---|---|---|
| Guides become large duplicated manuals | Orientation consumes the context needed for work | Keep entry points concise and link canonical contracts |
| Specifications are stale | Workers confidently preserve or introduce incorrect behavior | Verify against source and tests; report discrepancies |
| Ownership creates silos | Local fixes miss consumers and system effects | Permit cross-domain reading and require consumer consultation |
| Too many coordinators | Latency and reporting overhead exceed the benefit | Add levels only for real coordination needs |
| Every task starts a large team | Cost and contention increase | Activate owners according to affected contracts |
| Inherited transcripts dominate context | Specialists have little room for local reasoning | Use compact assignments and verify runtime context behavior |
| Swift and Rust diverge | One implementation violates shared guarantees | Assign one owner to the shared contract and require parity evidence |
| Shared files receive concurrent edits | Integration becomes ambiguous or loses changes | Assign a single editor and explicit integration order |
| Loading rules differ across clients | Required guidance is omitted or contradictory | Verify actual orientation in each supported client |
| Owner confidence substitutes for evidence | Missed impact is presented as certainty | Require source-backed reports and explicit uncertainty |
| Publication copies lose guidance or expose private procedure | Downstream agents lack context or private material leaks | Review projection rules and destination audience before publishing guides |

## Rollout and qualification

### Phase one inventory and contract coverage

Inventory every proposed ownership root, existing guide, interface specification, architecture reference, test entry point, and cross-port implementation. Identify components whose specifications are missing or incomplete. Build an ownership map from verified source boundaries rather than package names alone.

Completion means every pilot path has an owner or a recorded unresolved assignment, and the required behavioral reading exists with known gaps identified.

### Phase two one vertical pilot

Choose a real application path through a coordinating Kit and a supporting library. Include enough interaction to exercise coordination without starting with the repository's largest migration. Reconcile existing instructions and create the minimal guides for this slice.

The pilot should include a local implementation task, a cross-component contract change, and a case involving shared Swift/Rust behavior. An intentional stale-spec discrepancy can test whether agents verify rather than merely repeat guidance.

### Phase three evaluate fresh agents

Start fresh workers with compact assignments. Observe their actual reading, contract understanding, impact findings, edits, and validation. Compare with an ordinary workflow on comparable tasks using the same model, tools, revision, and acceptance cases. Avoid giving only one condition an answer-bearing report from an earlier run.

| Measure | What to record | Proposed acceptance condition |
|---|---|---|
| Orientation correctness | Contract explanation and source entry points | Correct answers to predetermined component questions |
| Impact coverage | Required affected consumers and contracts | No missed required update in the adjudicated pilot cases |
| Boundary discipline | Actual changed paths and overlapping edits | No unauthorized changes or unresolved write conflicts |
| Contract preservation | Behavioral and failure-path acceptance cases | All required cases pass |
| Cross-port behavior | Comparable Swift and Rust evidence | Required parity cases pass; exceptions are explicit |
| Context use | Instruction, transcript, source, and report tokens or bytes | Measured comparison with the baseline; no assumed savings |
| Coordination cost | Agent calls, wall time, duplicate reads, report volume | Benefit assessed against measured overhead |
| Recovery | Fresh worker resumes from repository guidance and a compact handoff | Required understanding recovered without the full conversation |
| Drift detection | Deliberate contract/source mismatch | Discrepancy identified and handled correctly |

Thresholds for speed and context savings should be set after baseline measurement. Correctness and scope discipline remain required even if the hierarchical approach costs more on a particular task. A small pilot establishes evidence for its cases, not universal coverage of the repository.

### Phase four expand and maintain

Extend the proven structure across the remaining Kits, libraries, Apple packages, and applications. Add ownership for cross-cutting build, benchmark, tooling, and publication surfaces. Retain specialized existing guidance where it is useful.

Only then decide whether additional runtime automation, role registration, generated indexes, or CI checks are justified. The first implementation can rely on well-structured files and explicit delegation; it does not require a new agent platform.

## Decisions to resolve during implementation

The core direction is established: hierarchical ownership, complete component-contract reading, selective implementation discovery, and cross-domain impact reporting. The following details remain implementation choices:

- Which component slice provides the best first pilot and representative change cases?
- Which existing specifications are sufficiently complete to serve as required reading?
- Which supported clients need instruction-loading verification?
- How will the runtime supply fresh or inherited context to workers?
- Will a task use isolated worktrees or coordinated writes in one checkout?
- Which cross-cutting files and concerns need explicit owners from the first pilot?
- Which current factory-worker instructions remain in their existing workflow, and how are they activated?
- Where will accepted operational guidance live after this design is qualified?

These choices do not require redefining the hierarchy. They determine how to make it reliable in the actual repository and execution environment.

## Component inventory at the inspected revision

**Kits:** AriaMcpKit, CognitionKit, ConvergenceKit, CorpusKit, FactExtractionKit, GeniusLocusKit, LocusKit, ModelRuntimeKit, NeuronKit, PersistenceKit, QueueKit, SynapseKit, VaultKit.

**Libraries:** AriaLexiconLib, ContextDistillLib, EideticLib, EngramLib, EstateEncryption, IntellectusLib, LatticeLib, LoopbackHTTP, MootProductIdentity, ObserverSink, OnnxRuntimeLib, SubstrateKernel, SubstrateLib, SubstrateML, SubstrateTypes.

**Apple packages:** MootFoundationModelsKit, MootIntentKit.

**Application directories:** Mootx01-App, Mootx01-Setup, aria-mcp-server, moot-agent-skills, moot-bridge, moot-math-speedtest, moot-memory-adapter, moot-mgr, mootx01.

This inventory establishes candidate locations for owner guides. It does not assert that every directory needs a permanently running agent or that all components have equally complete specifications.

## Evidence and delivery boundary

Repository observations refer to the pinned AgentZones snapshot above, inspected during this discussion and rechecked on 2026-10-13. The proposal draws on the existing package map, component manifests, scoped instructions, documentation-placement rules, and the user’s stated ownership model. It is an engineering design proposal, not an empirical claim that hierarchical agents outperform other workflows.

The only deliverable in this report-writing step is this report. Creating or modifying owner guides, restructuring root instructions, launching a pilot team, changing production code, and running behavioral qualification remain subsequent implementation work.
