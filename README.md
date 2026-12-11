<img src="docs/assets/dan-hero.png" alt="Code Chi Dan: turn any repo into a team of AI agents that ships. Every change planned, tested, reviewed and landed." width="100%">

<div align="center">

# Code Chi Dan

### Turn any repository into a team of AI coding agents that ships.

[code-chi.ai/dan](https://code-chi.ai/dan) · [How it works](#how-a-team-works) · [Status](#status) · [Set up a team today](#set-up-a-team-today) · [Contribute](#contribute)

**Gamma: usable today, moving fast. Full beta before Christmas.**

</div>

One agent cannot build a large product: its conversation fills up, and it does one thing at a time. Twenty agents
dropped into one repository overwrite each other's work, read the same files, run the same tests and cannot tell
what is finished. One person cannot direct twenty agents by hand.

Code Chi Dan (`ccdan`, launcher `codechi team`) turns a git repository into a working team of AI coding agents. It
sets the team up, gives each agent one job, and moves every change from a written task to tested code on the main
branch, so one person can have a team of agents build a product in parallel, with more work published each day,
fewer tokens spent on each change, and a record showing that the published code works.

Dan runs our own teams of coding agents every day: the teams that build Code Chi itself.

## How a team works

The team has two parts.

- **The floor builds the product.** The orchestrator splits each change into one request per zone (a set of
  folders one lane owns). A coordinator per zone writes the work orders, starts a lead for each request, runs the
  zone's tests and makes the zone's change into one reviewable squash. A reviewer approves it, and the integrator
  lands approved squashes in batches and runs the full build once per batch.
- **The workshop is you, with the designer.** You set the milestones and change the spec and the rules; the floor
  builds to them and proposes changes in writing.

Every change goes through the same steps: checked with [Code Chi Tao](https://github.com/codedaptive/tao), its
tests run and proven with [Code Chi Jin](https://github.com/codedaptive/jin), its history written with
[Code Chi Wuji](https://github.com/codedaptive/wuji), and the code read through
[Code Chi Ting](https://github.com/codedaptive/ting). A check runs again only when the files it covers changed or
its last run failed. Requests in one zone run side by side, even on the same files.

## Status

Dan is gamma: usable today, and its commands and setup are still changing quickly. Full beta comes before
Christmas. Coming:

- `ccdan init` doing every setup step for a new team (today part of it is by hand).
- A MOOT-aware mode that logs the team's trends (landings, send-backs by kind, stalls, cycle times) into
  [MOOT](https://mootx01.ai), and an optional deep MOOT mode in which the team keeps its decisions, findings and
  lessons in MOOT across sessions.

## Set up a team today

Today a team is set up by hand from a manifest, a TOML file that names the repository, the lanes (each lane's
folders and job) and the seats. The steps, each with what it checks and what it costs to skip, are in
[`docs/new-team.md`](docs/new-team.md): the mission, the repository, lanes drawn from the code's dependency graph,
the build and test commands, then the first start. `ccdan init` takes those steps over one by one; until it does,
the commands are `bin/codeteam init` (sets the team up from its manifest), `codeteam2 ensure-loop` (starts the
team) and `codeteam2 status` (shows each seat and what it is doing). Expect these to change before beta.

## How it fits Code Chi

[Code Chi](https://code-chi.ai) is a family of small command-line tools for people and AI coding agents who work in one
repository. Each is its own program, does one job and works alone. Dan is the one that runs the team and connects the
others.

| Tool | What it does |
|---|---|
| [Code Chi Ting](https://github.com/codedaptive/ting) | Reads the code and graphs it |
| [Code Chi Tao](https://github.com/codedaptive/tao) | Checks the code for lint against standards |
| [Code Chi Jin](https://github.com/codedaptive/jin) | Proves the code via tests and receipts |
| [Code Chi Wuji](https://github.com/codedaptive/wuji) | Keeps agents apart and lands their work in plain git |
| [Code Chi Xiu](https://github.com/codedaptive/xiu) | Changes code by name |
| **Code Chi Dan** | Runs a standing team of agents |
| [ccvcslib](https://github.com/codedaptive/ccvcslib) | The git library |
| [MOOT](https://github.com/codedaptive/mootx01-ce) | The memory layer for coding agents |

Dan works beside MOOT: MOOT keeps what your team learns from one session to the next.

## Contribute

Dan is moving fast and help is welcome: open an issue or a pull request.
