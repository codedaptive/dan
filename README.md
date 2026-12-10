<img src="docs/assets/dan-hero.png" alt="Code Chi Dan: turn any repo into a team of AI agents that ships. Every change planned, tested, reviewed and landed." width="100%">

<div align="center">

# Code Chi Dan

### Turn a git repository into a working team of AI coding agents.

</div>

One agent cannot build a large product. Its conversation fills up, and it does one thing at a time. Twenty agents
put into one repository with nothing to organise them overwrite each other's work, read the same files, run the
same tests, and cannot tell what is finished. And one person cannot direct twenty agents by hand.

Code Chi Dan turns a git repository into a working team of AI coding agents. It sets the team up from one manifest,
gives each agent one job, and moves every change from a written task to tested code on the main branch. One person
can then have a team of agents build a product in parallel, with a record showing that the published code works.

> **Status:** Dan is in gamma: usable today and moving fast, with a full beta before Christmas. Its commands still
> carry their working names, `codeteam`, `codeteam2` and `codeteam-land`, until one program, `ccdan`, replaces
> them. This page uses the names that work today.

## Get it

Dan has no installer, package or release yet. You clone the repository and run its scripts from the checkout:
`bin/` holds the setup and landing tools, and `v2/bin/` the runtime. The repository is private today:

```
git clone https://github.com/codedaptive/codeteam
cd codeteam
```

You need:

- **macOS.** The landing runners are launchd services.
- **git** and **Python 3.11 or later** (Homebrew's `/opt/homebrew/bin/python3`).
- **Claude Code**, which runs each agent.
- **herdr**, the terminal workspace the runtime starts the agents in.
- **Code Chi Wuji, Tao and Jin** (`ccwuji`, `cctao`, `ccjin`). The team's check reports each tool a manifest
  lists under `tools` against its newest release.

## First success

You set up a throwaway team, start its loop, send its orchestrator one message and stop it again. Never point
these steps at a team that is already running: every team's manifest in `teams/` is live.

**1. Write a manifest.** Copy a small one, such as `teams/tao.toml`, to `teams/<scratch>.toml`, and give it its own
product name, repository and folders. Its `[v2]` table (`teams/tao.toml` has one) lets the runtime start it; give it
a herdr session of its own, so the scratch team stays apart from the teams already running in `codeteam`:

```toml
[v2]
herdr_session = "scratch"
```

**2. See what setup would make, then make it.**

```
bin/codeteam init teams/<scratch>.toml --all-lanes --dry-run
bin/codeteam init teams/<scratch>.toml --all-lanes
```

`--dry-run` lists each worktree it would create and writes nothing. Without it, `init` makes the zone folders, the
runtime home, the message channels, the `.claude` links and each agent's role. It is safe to run again. `--lanes A,B`
sets up only the zones you name.

**3. Check the setup.**

```
bin/codeteam-check-team <scratch>
```

It prints one `PASS`, `FIX` or `INFO` line per check, a `FIX` with a hint when it has one, and exits 1 while anything needs
fixing.

**4. Start the loop, and talk to the team.**

```
v2/bin/codeteam2 up teams/<scratch>.toml --loop-only
v2/bin/codeteam2 status teams/<scratch>.toml
v2/bin/codeteam2 say teams/<scratch>.toml general you REQUEST Orc-<Scratch> "Say hello in one line."
```

`--loop-only` starts only the loop. The orchestrator starts when the message reaches it, and `status` shows each
agent's state and its mail. `up` always renders the roles; without `--loop-only` it also starts the standing
agents, one at a time.

**5. Stop it.**

```
v2/bin/codeteam2 down teams/<scratch>.toml
```

That asks every agent to exit (one with unsent text or a permission prompt is left running) and stops the loop
starting or delivering anything. [`docs/new-team.md`](docs/new-team.md) is the full checklist for a real team: zones that
match the code, build settings, hooks, the landing runners (`bin/codeteam-land teams/<team>.toml install-hook`, and
`service install` for the runners) and the first work order end to end.

## When it fails

| You see | Do this |
|---|---|
| `FIX` lines from `codeteam-check-team` | Each names what is wrong, and most carry a hint. Fix them, then run the check again |
| An agent that does not answer | `v2/bin/codeteam2 status teams/<team>.toml` shows each agent's real state and its waiting mail |
| You want to see what the team is saying | `v2/bin/codeteam2 tail teams/<team>.toml` follows the messages live |
| You want to watch the agents work | `herdr session attach <session>`, the manifest's `herdr_session` (`codeteam` by default); `ctrl+b q` detaches |
| The loop or herdr's server has stopped | `v2/bin/codeteam2 ensure-loop teams/<team>.toml` starts them again if the team is up |
| The team is in a bad state | `v2/bin/codeteam2 down teams/<team>.toml`, then `up` again |
| An agent's edit is refused by the zone guard | By design: the file belongs to another zone, and that zone's coordinator does the work |

## Why try it

Each piece below is in the code today, and each removes a pain you meet when many agents share one repository.

- **Agents stop overwriting each other.** The repository is cut into zones, each owned by one coordinator. A guard
  hook makes an edit outside an agent's zone fail, so two agents never fight over a file.
- **Each task gets its own folder.** Code Chi Wuji gives every request a folder of its own, holding the paths it
  needs, so half-done work never sits in someone else's tree.
- **Nothing reaches the main branch untested or unapproved.** Every change goes the same way: a request, joined into
  its zone, squashed into one change, approved, landed on an integration branch and tested there, and only then
  published.
- **The machine does not drown in test runs.** Builds and tests go through one queue, so twenty agents' runs take
  turns instead of starting at once.
- **Agents are not interrupted mid-thought.** The runtime delivers a message only when its agent is idle, and starts
  an agent when mail arrives for it.

## MOOT compatible

Dan works with [MOOT](https://mootx01.ai), long-term memory for AI agents. Today:

- **An idle agent is cleared only after its handoff is safe.** With `[v2] idle_mode = "clear"` (the default is to
  compact), when MOOT answers, an idle agent is first asked to file its handoff in MOOT. The loop clears the agent
  (ends it, for a zone coordinator) only once that handoff reads back from MOOT, and its next start resumes from it.
  If MOOT does not answer, or the handoff does not read back, the loop compacts the agent instead.
- **Zone coordinators file what they did.** A coordinator that pushes or closes a request is asked, once, to file a
  MOOT memory of what changed, why and what is left.

Coming: a MOOT-aware mode that logs the team's trends and states into MOOT (landings, send-backs by kind, stalls,
cycle times), and a deep mode in which the team keeps its decisions, findings and lessons in MOOT across sessions.

## What is in this repository

| Path | What |
|---|---|
| `bin/codeteam` | Setup: `init`, roles, status and the first runtime |
| `v2/` | The runtime on herdr: `v2/bin/codeteam2` starts the agents and delivers their mail |
| `bin/codeteam-land`, `bin/land_v55/` | Landing: work orders, zone squashes, approval, landing and publishing |
| `bin/codeteam-check-team` | Checks a team's setup |
| `zone/`, `share/` | Zone build and test targets, the build queue's helpers, and the hooks agents run under |
| `teams/` | Every team's manifest |
| `docs/design/` | The specs; [`SPEC-branch-flow-v5.5.md`](docs/design/SPEC-branch-flow-v5.5.md) is how work flows |
| `docs/adr/` | Why and when each spec changed |
| `docs/interfaces/` | The interfaces between the parts |
| `tests/`, `v2/tests/` | The tests |

## How it fits Code Chi

Code Chi is a family of tools for teams of coding agents. Each tool does one job; Dan is the one that connects
them.

| Tool | What it does |
|---|---|
| **Code Chi Dan** | Turns a git repository into a working team of coding agents and moves each change from a written task to tested code (this repository). Its own command, `ccdan`, comes next; today the commands are `codeteam`, `codeteam2` and `codeteam-land` |
| Code Chi Ting (`ccting`) | Reads a repository's source into an index and answers questions about the code from it |
| [Code Chi Tao](https://github.com/codedaptive/tao) (`cctao`) | Checks code against the rules a repository has chosen |
| [Code Chi Jin](https://github.com/codedaptive/jin) (`ccjin`) | Runs a repository's tests and builds and keeps a receipt of each run |
| [Code Chi Wuji](https://github.com/codedaptive/wuji) (`ccwuji`) | Writes git history for a team of agents; the repository stays plain git |
| Code Chi Xiu (`ccxiu`) | Will change source code by name; its commands are not wired yet |
| [`ccvcslib`](https://github.com/codedaptive/ccvcslib) | The Rust library the Code Chi tools read version control through |

Dan leaves each of those jobs to its tool. On a team on the v5.5 landing flow, Wuji writes the git history, Tao
checks the rules, and Jin runs the tests, which Dan's build queue schedules. Today the agents ask CodeGraph about the
code; Ting is what comes next.

## Contributing

The repository is private, and it is built by its own team of agents. Each change is a work order in one zone,
landed through `codeteam-land`. An agent starting here reads [`AI_START_HERE.md`](AI_START_HERE.md) first;
[`llms.txt`](llms.txt) is the index.

Run the tests from the checkout:

| Purpose | Command |
|---|---|
| The runtime's unit tests | `python3 -m pytest -q v2/tests` |
| One runtime test | `python3 -m pytest -q v2/tests/test_v2.py -k <name>` |
| `bin/codeteam` still parses | `python3 -m py_compile bin/codeteam` |
| `bin/codeteam`'s shell tests (slow; makes git worktrees in a scratch folder) | `tests/run.sh` |
