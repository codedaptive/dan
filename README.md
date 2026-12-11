<img src="docs/assets/dan-hero.png" alt="Code Chi Dan: turn any repo into a team of AI agents that ships. Every change planned, tested, reviewed and landed." width="100%">

<div align="center">

# Code Chi Dan

### Turn a git repository into a working team of AI coding agents.

[code-chi.ai/dan](https://code-chi.ai/dan) · [First run](#first-run) · [What it needs and what it touches](#what-it-needs-and-what-it-touches) · [How a team works](#how-a-team-works) · [When it fails](#when-it-fails) · [How it fits Code Chi](#how-it-fits-code-chi) · [Contributing](#contributing)

</div>

An AI coding agent's conversation fills up, and it does one thing at a time. Put several agents in one repository
with nothing to organise them and they edit the same files, run the same tests again, and cannot tell what is
finished. Code Chi Dan sets a team up from one manifest, gives each agent one job in one part of the repository, and
takes every change through the same steps, from a written task to tested code on the main branch.

Dan runs the agent teams that build the Code Chi tools, on the Mac where they are built.

> **Status: gamma.** Usable today and changing fast; beta by 24 December 2026. What runs today: from a clone of this
> repository, `bin/codeteam` sets a team up, `v2/bin/codeteam2` starts and runs its agents, and `bin/codeteam-land`
> lands their work. One command, `ccdan`, will replace those three; it is not built yet. Today `init` sets up a
> team's folders, branches and roles on any Mac, but starting its agents also needs the agent files and rule files
> each role loads, and those are not in this repository yet. That is the next step.

## First run

Install (macOS; you need git, Python 3.11 or later, and Claude Code run at least once):

```sh
git clone https://github.com/codedaptive/dan ~/dan
```

There is no release or package yet: you run the scripts from the clone.

Set up a two-zone team on a throwaway repository and see what Dan makes. First the repository, at the place Dan's
layout expects it:

```sh
mkdir -p ~/team-hello/design && cd ~/team-hello/design
git init -q -b main hello-main && cd hello-main
mkdir src docs && echo "print('hi')" > src/app.py && echo "# notes" > docs/notes.md
git add -A && git commit -qm start && cd ~
```

Then the manifest, `~/hello.toml`. Each `[[lanes]]` entry is a zone: a folder of the repository that one agent owns.

```toml
product = "hello"
repo = "~/team-hello/design/hello-main"
base = "main"
worktree_root = "~/team-hello"
local_only = true   # push nothing to origin

[[lanes]]
name = "app"
path = "src"
job = "app: the program in src/."

[[lanes]]
name = "docs"
path = "docs"
job = "docs: the documentation in docs/."

[land]
enabled = true
v55 = true
history = "ccwuji"
```

Ask what setup would do, then do it. This is what it printed, with the home folder written as `~`:

```console
$ ~/dan/bin/codeteam init hello.toml --all-lanes --dry-run
codeteam init hello (factory): repo hello, base main
  lanes (2): app, docs
  assistants: none; links: none
  team folder: ~/team-hello
  dry run: nothing changed
$ ~/dan/bin/codeteam init hello.toml --all-lanes
codeteam init hello (factory): repo hello, base main
  lanes (2): app, docs
  assistants: none; links: none
  team folder: ~/team-hello
  WARN: no claude_source; claude home starts empty
  branch integration: created from main
  roles: rendered for orc, 0 assistants, 2 lanes
  trusted 3 launch folders in ~/.claude.json
done. Next: codeteam launch ~/hello.toml all
```

`init` made the team folder `~/team-hello`: one folder per zone under `workcrews/` (`app`, `docs`), the
orchestrator's folder under `design/`, the message log `team/general.log`, and one role for each agent in
`team/roles/` (`orc.md`, `app.md`, `docs.md`), which says what that agent does and which commands it uses. It added an
`integration` branch to the repository and marked the three folders the agents start in as trusted in
`~/.claude.json`. It is safe to run again. The `WARN` line is the gap named under Status: no agent files are given
(`claude_source`), so the agents would start without them. The last line still names `codeteam launch`; on a v5.5
team the runtime is `v2/bin/codeteam2 up`.

To remove everything the first run left:

```sh
rm -r ~/team-hello ~/hello.toml ~/dan
```

and delete the three `~/team-hello/...` entries under `projects` in `~/.claude.json`.

## What it needs and what it touches

| | |
|---|---|
| **Platforms** | macOS only. It runs every day on macOS on Apple silicon; nothing else is tested. The landing runners are launchd services |
| **Required** | git; Python 3.11 or later; [Claude Code](https://claude.com/claude-code), which runs each agent under your own Claude login; herdr, the terminal workspace the runtime starts the agents in; [Code Chi Wuji](https://github.com/codedaptive/wuji) (`ccwuji`), which cuts each request's folder and writes the git history (`history = "ccwuji"`) |
| **Used when the manifest says so** | [Code Chi Jin](https://github.com/codedaptive/jin) (`ccjin`) runs the tests when the manifest's `[land] root_files` lists `jin.toml`; otherwise Dan keeps its own test records. [Code Chi Tao](https://github.com/codedaptive/tao) (`cctao`) checks the rules where the team's check command runs Dan's `tool-check`. Code Chi Ting is not used yet |
| **Writes in your repository** | Branches: `integration`, one `zone/<zone>` per zone, and the request branches Wuji makes. A request's commits come into a zone with `join`, and a zone's work leaves as one squash. Records under `validation/` (Jin's receipts, where Jin is used) |
| **Writes in your home folder** | The team folder named by `worktree_root`: zone folders, request folders, roles, message logs, the landing records and each agent's ledger and scratchpad. Trust entries for the agents' folders in `~/.claude.json`. The landing runners, when you install them (`bin/codeteam-land <manifest> service install`), as launchd services |
| **Network** | Dan calls one service: the runtime asks a MOOT on this machine (`http://127.0.0.1:4242`) whether a handoff is safe, and carries on without it when none answers. With `backup` on (the default), it pushes every branch it moves, never the base, to your repository's `origin`; `local_only = true` stops that. Each agent is a Claude Code session and talks to Anthropic as Claude Code does |
| **Local records** | In the team folder: `team/general.log` and one log per channel (every message between agents), `team/sessions.json` (each agent's session), the landing records (queue, approvals, findings), and the questions the team has for you (`team/questions.md`) |
| **Cost** | Each running agent is one Claude Code session on your account. We have not yet measured what a small run costs |

## How a team works

The team has two parts.

- **The floor builds the product.** The orchestrator splits each change into one request per zone. A coordinator per
  zone writes the work orders, starts a lead for each request, runs the zone's tests and makes the zone's work into
  one squash. An approving agent reviews the squash, and the integrator lands approved squashes on the integration
  branch, tests them there once per batch, and only then publishes them to the base branch.
- **The workshop is you, with the designer.** You set the milestones, decide the spec and the rules, and answer the
  questions the team enters for you in `team/questions.md`. No step waits for your approval by default; you approve
  by answering those questions and by deciding what the team builds.

**Each request has its own folder.** Requests in one zone run side by side, each in a folder Wuji cuts for it, even
when two change the same file. No agent works in another's folder. The later request to join is moved onto the
zone's newest work; a conflict goes back to that request's lead.

**Checks.** On a team that uses Jin, Dan asks Jin for every test run, and Jin decides whether the check runs again,
by its own rules: [what makes a check run again](https://github.com/codedaptive/jin#what-makes-a-check-run-again).

**Agents stay in their zone.** A hook refuses an agent's edit outside the folders its zone owns.

**Start, stop and pause.** The runtime commands take the manifest:

| Command | What it does |
|---|---|
| `v2/bin/codeteam2 up <manifest>` | Renders the roles, starts the loop and the standing agents. `--loop-only` starts only the loop; an agent starts when mail arrives for it |
| `v2/bin/codeteam2 status <manifest>` | Each agent's state and its waiting mail |
| `v2/bin/codeteam2 say <manifest> general you REQUEST <agent> "<text>"` | Sends an agent a message |
| `v2/bin/codeteam2 tail <manifest>` | Follows the messages live |
| `v2/bin/codeteam2 down <manifest>` | Asks every agent to exit and stops the loop |
| `v2/bin/codeteam2 halt <manifest>` | Stops the team and keeps it stopped (`team/HALTED`) until `unhalt` |

[`docs/new-team.md`](docs/new-team.md) is the checklist we use to set up a real team: zones that match the code's
dependency graph, build settings, hooks, the landing runners, and one work order end to end.

## When it fails

| You see | Do this |
|---|---|
| `FileNotFoundError: ... .claude.json` from `init` | Run Claude Code once, so `~/.claude.json` exists |
| `FIX` lines from `bin/codeteam-check-team <team>` | Each names what is wrong, and most carry a hint. Fix them and run the check again |
| An agent that does not answer | `v2/bin/codeteam2 status <manifest>` shows each agent's state and its waiting mail |
| The loop has stopped | `v2/bin/codeteam2 ensure-loop <manifest>` starts it again if the team is up |
| The team is in a bad state | `v2/bin/codeteam2 down <manifest>`, then `up` again |
| An agent's edit is refused by the zone guard | By design: the file belongs to another zone, and that zone's coordinator does the work |

## MOOT compatible

Dan works with [MOOT](https://github.com/codedaptive/mootx01-ce), the memory layer for coding agents. Today:

- **An idle agent is cleared only after its handoff is safe.** With `[v2] idle_mode = "clear"` (the default is to
  compact), when MOOT answers, an idle agent is first asked to file its handoff in MOOT. The loop clears the agent
  only once that handoff reads back from MOOT, and its next start resumes from it. If MOOT does not answer, or the
  handoff does not read back, the loop compacts the agent instead.
- **Zone coordinators file what they did.** A coordinator that pushes or closes a request is asked, once, to file a
  MOOT memory of what changed, why and what is left.

Coming: a MOOT-aware mode that logs the team's landings, send-backs by kind, stalls and cycle times into MOOT, and a
deep mode in which the team keeps its decisions, findings and lessons in MOOT across sessions.

## How it fits Code Chi

[Code Chi](https://code-chi.ai) is a family of small command-line tools for people and AI coding agents who work in
one repository. Each is its own program and does one job. Ting, Tao, Jin, Wuji and Xiu each work alone; Dan is the
one that connects them, and it needs Wuji (see [What it needs](#what-it-needs-and-what-it-touches)).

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

## What is in this repository

| Path | What |
|---|---|
| `bin/codeteam` | Setup: `init`, roles, status |
| `v2/` | The runtime on herdr: `v2/bin/codeteam2` starts the agents and delivers their mail |
| `bin/codeteam-land`, `bin/land_v55/` | Landing: work orders, zone squashes, approval, landing and publishing |
| `bin/codeteam-check-team` | Checks a team's setup |
| `zone/`, `share/` | Zone build and test targets, the build queue, and the hooks agents run under |
| `roles/` | The role templates `init` renders for each agent |
| `docs/design/` | The specs; [`SPEC-branch-flow-v5.5.md`](docs/design/SPEC-branch-flow-v5.5.md) is how work flows |
| `docs/adr/` | Why and when each spec changed |
| `tests/`, `v2/tests/` | The tests |

## Contributing

Dan is built by its own team of agents, and each change lands through `codeteam-land`. Issues and pull requests are
welcome. An agent starting here reads [`AI_START_HERE.md`](AI_START_HERE.md) first; [`llms.txt`](llms.txt) is the
index.

| Purpose | Command |
|---|---|
| The runtime's unit tests | `python3 -m pytest -q v2/tests` |
| One runtime test | `python3 -m pytest -q v2/tests/test_v2.py -k <name>` |
| `bin/codeteam` still parses | `python3 -m py_compile bin/codeteam` |
| `bin/codeteam`'s shell tests (slow; makes git worktrees in a scratch folder) | `tests/run.sh` |
