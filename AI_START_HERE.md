# AI Start Here: Code Chi Dan

You are an AI agent arriving at this repository. Read this page before you change anything.

## What it is

Code Chi Dan turns a git repository into a working team of AI coding agents. It sets the team up, gives each agent
one job, and moves every change from a written task to tested code on the main branch.

Its commands still carry their working names: `bin/codeteam` (setup), `v2/bin/codeteam2` (the runtime) and
`bin/codeteam-land` (landing).

## The one rule

**`main` is live for every team.** Every running team's loop, hooks and scripts run from the checkout of `main`, so
each change that reaches it reaches every team at once.

- Never edit a live checkout. Work in your own folder.
- Never test against a live team. Use a throwaway team or a scratch session, and remove it after.
- A running team's manifest is live: a change to it is a change to that team.

## Where things live

| What | Where |
|---|---|
| The spec: how work flows | `docs/design/SPEC-branch-flow-v5.5.md`, and the other specs in `docs/design/`. They are in the team's development repository and are not published |
| ADRs | `docs/adr/`: the record of why and when the spec changed. Build from the spec, not from an ADR. Not published either |
| Interfaces between the parts | [`docs/interfaces/`](docs/interfaces/) |
| Setting up a new team | [`docs/new-team.md`](docs/new-team.md) |
| The runtime's runbook | [`v2/README.md`](v2/README.md) |
| The charter and the team rules | Not in this repository. Each session loads them from its team folder's `team/claude/rules/` (`charter.md`, `global.md`, `product.md`, `crew.md`), generated from the agent catalog |

## Where the code lives

| Path | What |
|---|---|
| `bin/codeteam` | The first command-line tool: setup, roles, status |
| `v2/` | `codeteam2`, the loop on herdr that starts agents and delivers their mail |
| `bin/codeteam-land`, `bin/land_v55/` | Landing: work orders, zone squashes, approval, landing, publishing |
| `zone/`, `share/` | Zone build and test targets, hooks, compile slots |

To find code, its callers and what a change reaches, search with `rg` and read the files. Code Chi Ting will answer
those questions as a code index; it is not wired into Dan yet.

## Run the tests

| Purpose | Command |
|---|---|
| v2's unit tests | `ccjin run v2-tests` |
| One v2 test | `ccjin run -- python3 -m pytest -q v2/tests/test_v2.py -k <name>` |
| `bin/codeteam` still parses | `python3 -m py_compile bin/codeteam` |
| `bin/codeteam`'s shell tests (slow; makes git worktrees in a scratch folder) | `ccjin run tests-run-sh` |

## Code Chi

Dan is part of [Code Chi](https://code-chi.ai), a family of small command-line tools for people and AI coding agents
who work in one repository. Works with [MOOT](https://github.com/codedaptive/mootx01-ce).

[`README.md`](README.md) is the same ground for a person; [`llms.txt`](llms.txt) is the index.
