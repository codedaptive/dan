<img src="docs/assets/dan-hero.png" alt="Code Chi Dan takes a change through planning, coding, testing and review to a landed commit." width="100%">

# Code Chi Dan

Dan coordinates a team of AI coding agents in one Git repository. Each task gets a separate working
folder, so two agents can change the same file without overwriting each other's edits. Dan combines
finished work on an integration branch and checks the combined change before updating the team's
base branch. That process is called **landing**.

[First run](#first-run) · [Set up a team](docs/new-team.md) · [Run a team](#run-a-team) ·
[How a change lands](#how-a-change-lands) · [Contributing](CONTRIBUTING.md)

## Install

**Platforms** — macOS | Linux | Windows

Run Dan from a checkout. The setup preview needs Git and Python 3.11 or later.
The shell examples start in the root of the clone after installation.

```sh
git clone https://github.com/codedaptive/dan.git
cd dan
python3 bin/codeteam --help
```

For a running team, install the [GitHub CLI](https://cli.github.com/), [Claude Code](https://claude.com/claude-code),
[herdr](https://herdr.dev) and the tools below. Dan runs each agent in a separate terminal pane in herdr.
The [team setup guide](docs/new-team.md) explains how to supply agent definitions and
[connect tools through the Model Context Protocol](docs/new-team.md#9-review-permissions-and-tools).

| Tool | What Dan uses it for |
|---|---|
| [Wuji](https://github.com/codedaptive/wuji) (`ccwuji`) | Creates working folders and records changes in Git. |
| [Tao](https://github.com/codedaptive/tao) (`cctao`) | Checks the repository's coding rules. You can configure a different checker in the manifest. |
| [Jin 2.0](https://github.com/codedaptive/jin) (`cjin`) | Selects tests from the files they use and tells Dan whether a specific commit passed. |

## First run

Preview a team in a temporary folder. A **manifest** is a TOML file that names the repository,
the base branch and the parts of the repository the team owns. Each part is a **zone**.
The [example manifest](docs/examples/two-zone.toml) calls its two zones `app` and `docs`.
Each `[[lanes]]` entry assigns one of them to a coordinator.

```sh
demo=$(mktemp -d)
repo="$demo/team-hello/design/hello-main"
git init -q -b main "$repo"
mkdir "$repo/src" "$repo/docs"
printf "print('hello')\n" > "$repo/src/app.py"
printf '# Hello\n' > "$repo/docs/notes.md"
git -C "$repo" add src docs
git -C "$repo" -c user.name=Demo -c user.email=demo@example.org commit -qm "Start hello"
printf 'repo_name = "hello"\n' > "$demo/hello.toml"
cat docs/examples/two-zone.toml >> "$demo/hello.toml"
HOME="$demo" python3 bin/codeteam init "$demo/hello.toml" --all-lanes --dry-run
```

The temporary home keeps the example's `~` paths inside the demo. Look for `lanes (2): app, docs`
and `dry run: nothing changed`. Dan also prints `would stop` at the mission check.
A mission tells the agents what to build and how to recognize success. This preview leaves it
out so you can see how Dan reports a missing prerequisite before it writes team files.

For your repository, follow [Starting a team](docs/new-team.md) to write the mission, configure
Jin and start the agents.

## What it needs and what it touches

- **Repository.** Setup creates the integration branch and configures Wuji's Git guard.
  The team can publish to the manifest's `base` branch without a manual prompt. Choose a dedicated
  base branch if you want to review the result before merging it into a release branch.
- **Remotes.** Wuji normally pushes the published base to `origin`. Dan no longer makes
  hourly Git copies of working branches. Review [the remote settings](docs/new-team.md#2-choose-the-repository-and-remotes)
  before setup.
- **Team files.** Under `worktree_root`, Dan stores working folders, roles, session records,
  messages and landing decisions. Setup can add a documentation agent to the manifest,
  register the team with herdr and install background services.
- **Agent access.** Agents run with your account's permissions. Setup can mark launch folders
  as trusted in `~/.claude.json`. Set `trust = false` at the top of the manifest to skip this step;
  the Director's external `CLAUDE.md` include check still runs and sets or clears its include approval.

## Run a team

The scheduler starts agents and delivers their messages. In the commands below, `$manifest`
is the absolute path to a team manifest you initialized.
A new team starts halted. Use `unhalt` after the [setup checks](docs/new-team.md#11-check-and-start-the-team).
For a team you previously stopped with `down`, use `up`.

| Command | Purpose |
|---|---|
| `python3 v2/bin/codeteam2 up "$manifest"` | Start the scheduler and the team's standing agents. |
| `python3 v2/bin/codeteam2 status "$manifest"` | See which agents are running and whose messages are waiting. |
| `python3 v2/bin/codeteam2 tail "$manifest"` | Follow the team's conversation. |
| `python3 bin/codeteam-land "$manifest" findings --open` | List unresolved review findings. |
| `python3 v2/bin/codeteam2 down "$manifest"` | Ask the sessions to exit and stop new launches. |
| `python3 v2/bin/codeteam2 halt "$manifest"` | Keep the team stopped across restarts. |
| `python3 v2/bin/codeteam2 unhalt "$manifest"` | Clear the halt and resume the team. |

The **orchestrator** is the agent that divides work among zones. From your own shell, send it a
request on the team's general channel. The sender here is `you` and the recipient is `orc`.

```sh
python3 v2/bin/codeteam2 say "$manifest" general you REQUEST orc "Plan a fix for empty input."
```

## How a change lands

1. **Assign a request.** The zone coordinator gives a lead agent a goal and a completion
   condition. Wuji creates a Git worktree, a separate checkout for that request.
2. **Join the zone.** The lead saves the change, checks it and has it reviewed. If the zone
   moved in the meantime, Wuji rebases the request onto the new commit. Jin selects the tests
   for that combination. A conflict goes back to the lead in the same folder.
3. **Review a squash.** The coordinator checks the joined work and combines it into one commit,
   called a squash. A reviewer or the team's automated approval rules decide whether it can land.
4. **Publish a batch.** The integrator merges approved squashes on the integration branch.
   Dan asks Jin to check the combined work, then verifies that the exact commit about to be
   published still passes. If the branch moves, the earlier result cannot authorize publication.
5. **Follow up.** Dan brings zones forward to the new base and routes review findings to the
   owners of the affected files. A `FIX-FORWARD:` line in a squash message records work to
   address in a later change.

For the commands behind each step, see [Checking a landing rule](docs/gate-change.md).

## Inside Dan

The command scripts in [bin/](bin/), the [session launcher](v2/bin/codeteam2) and the
Claude Code hooks in [share/claude-hooks/](share/claude-hooks/) call Python packages in
[lib/dan/](lib/dan/).
[Role templates](roles/) tell each agent which tasks it owns. The
[agent guide](AI_START_HERE.md) maps those tasks to packages, interfaces and checks.
