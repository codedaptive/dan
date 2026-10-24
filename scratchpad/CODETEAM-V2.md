# codeteam v2: on herdr, with moot as the messaging layer

Tracker and design for this effort. Read it at the start of every session; update it after every step.
Started 2026-10-24 (Bob): build a new version of codeteam on herdr, with moot (QueueKit and MCP push)
as the messaging layer between agents. Prove it on a smoke-test project and on a COPY of fulcrum,
never fulcrum itself. Then the forge team (still on codeteam v1) studies v2 and works out how forge
assimilates it: forge's own canon already names the three parts (framework plane = codeteam's process,
dispatch plane = the runtime, intelligence plane = GeniusLocus, i.e. moot).

## Where we are

- 2026-10-24 05:00: phases 1, 3, 5 and 6 done on the smoke project, phase 2's interim transport and phase 4's
  messaging done (moot push waits on moot); phase 7 (a copy of fulcrum) running. Built overnight while Bob slept;
  see v2/MORNING.md first, then v2/RESULTS.md, v2/DECISIONS.md (every choice and what was not chosen), v2/README.md.
  Phase 7 done 04:12 (fulcrum copy baseline). A repeatable smoke run (v2/smoke/run.py) passes from scratch.
  Next: phase 8 (forge studies v2), moot push transport, v2 role templates, events instead of polling.
- codeteam v1 keeps running moot, aimodel, bench and forge throughout. v2 touches only its own sandbox.

## The three layers

| Layer | v1 today | v2 |
|---|---|---|
| Runtime: sessions, windows, who is working or stuck | tmux groups and Terminal tabs; launch scripts + procreg PIDs; tick and patrol guess idle from transcript age; the cap swaps lanes on that guess | herdr: one server, a workspace per team, a pane per session; `agent start` (or our launch script run in a pane and detected); real per-pane state (working, blocked, done, idle) pushed as events; layouts and Claude sessions restored after a restart |
| Messaging: requests, answers, notes between sessions | channel files + `codeteam watch` typing text into the session (woke sleeping lanes, fragile /compact, can type into a permission dialog) | moot: each message a QueueKit item in the team's estate, delivered to the session by MCP push; a durable, searchable record. herdr's `agent prompt` (refuses a blocked agent) as the fallback and for runtime commands like /compact |
| Process: what makes a team a team | manifest, roles, zones and the zone guard, the exchange -> integration flow, test records, the test flow, the branch rule and sweep, the settled-by-spec ledger, driven compaction | carried over, cleaned up; the parts that only existed to work around the runtime (procreg, idle guessing, watcher typing) are dropped |

## Test beds (never the real fulcrum)

- **Smoke project**: a small fake repo made for this, with two or three zones, a tooling lane and
  scripted, checkable tasks (add a function and its test, a cross-zone request, a question settled by
  spec, a stuck agent, a restart). Repeatable, minutes per run.
- **fulcrum copy**: a separate clone in a sandbox folder, its GitHub remote removed so nothing can be
  pushed, its own team folder and its own MOOT pin. A real-sized repo for a real mission (a test baseline).

## Phases (each done with its evidence)

| # | Phase | Done means |
|---|---|---|
| 0 | Decisions | Bob's answers below |
| 1 (done) | herdr primitives | herdr installed; on the smoke project: a Claude session started in a pane, its state seen working -> idle -> blocked, a prompt delivered and refused while blocked, a server restart restoring the session; our hooks unaffected |
| 2 (interim done) | Messaging transport | Interim: a message recorded in moot (QueueKit item) and delivered with herdr `agent prompt`; the transport behind one interface. Later, when moot has MCP push: the same message delivered by push, nothing else changed |
| 3 (done) | v2 skeleton | `codeteam2 launch` builds a team's workspace in herdr from the manifest; roles, hooks and the zone guard as in v1 |
| 4 (done on the interim store) | Messaging on moot | requests, answers, notes, the settled ledger's traffic over moot; v1's channel files and watcher gone |
| 5 (done) | State-driven scheduling | the lane cap, wake, sleep, patrol and driven compaction on herdr's real state |
| 6 (done) | Smoke runs | the scripted tasks pass end to end, repeatably |
| 7 (done: read-only test baseline, 3 lanes) | fulcrum copy | one real mission (test baseline) run by a v2 team on the copy |
| 8 | Hand-off to forge | the forge team studies v2 and writes how forge assimilates it |

## Decisions

| When | Decision | By |
|---|---|---|
| 2026-10-24 | Build codeteam v2 on herdr; moot as messaging; smoke project and a fulcrum copy only; then forge studies it | Bob |
| 2026-10-24 | v2 in Python, reusing v1's zone guard, zone-tool, sweep and hooks | Bob |
| 2026-10-24 | MCP push: the MCP specification now has a push message, and Claude Code already supports it. moot gains push support in the coming weeks (on moot's ledger of planned work). Until then v2 carries messages through moot's records plus herdr's `agent prompt`, built so the transport switches to moot push without changing the rest | Bob |
| 2026-10-24 | v2 lives in the codeteam repo (v2/ and bin/codeteam2), sharing the hooks and zone-tool with v1 | codeteam session (default; Bob may move it) |

## Open questions for Bob (one at a time)

1. (decided: Python)  2. (decided: MCP spec push; moot adds it in the coming weeks)  3. (default: inside codeteam)
