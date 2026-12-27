# Starting a team

A team works on one Git repository. Its **manifest** is a TOML file that assigns files to
agents and tells Dan where to build, check and publish changes. Start with the
[two-zone example](examples/two-zone.toml) and the [installation instructions](../README.md#install).

Run the commands from the Dan checkout. Set `manifest` to the absolute path of your own
manifest under a `teams` directory. Use a unique filename that matches the product name in
your agent catalog. For a new product named `hello`, make a working copy as follows.

```sh
manifest="$PWD/teams/hello.toml"
cp -i docs/examples/two-zone.toml "$manifest"
```

If the file already exists, decline the overwrite and choose a new name. Edit the copy
to match your repository before running setup.

## 1. Write the mission

Describe the product, the packages it contains, the checks each package needs and the
outcome that counts as done. Give the team a concrete acceptance case. For example, a
command that imports a file should say what happens when the file is empty.

Set the top-level `mission` key to the file you wrote. Relative paths start at the manifest's
directory. With no setting, Dan reads `team/MISSION.md` under `worktree_root`.

## 2. Choose the repository and remotes

Set `product`, `repo`, `base` and `worktree_root` above the first TOML table. Use a dedicated
team folder for `worktree_root`. Point `repo` at a checkout of `base` with an initial commit.
For a landing team, `init` detaches a checkout on `base` at its tip; it also accepts an already-detached
checkout at that commit or an ancestor and leaves it in place. A dry run shows the detach when needed.
The usual layout is a checkout named after the repository and branch under the team's
`design` directory. Set `repo_name` if the checkout's name differs from the repository name.

Setup checks that the Git remote `origin` is reachable and that the GitHub CLI is signed in.
Use an HTTPS remote for GitHub. Check the account with `gh auth status`.

Decide where published work goes.

| Operation | Setting |
|---|---|
| Publish the integration commit | Wuji advances `base` and normally pushes it to `origin`. To move only the local base, run `git config --local codeteam.publishPush false` in the product checkout. |
| Keep a practice team isolated | Use a disposable remote, set `local_only = true` to disable the sweep's GitHub deletions and set the Git publication option above. |

Dan no longer makes hourly Git copies of working branches. The retired `mirror_remote` and
`mirror_min` settings are ignored; `mirror_remote = ""` no longer disables the sweep's GitHub
deletions. Use `local_only = true` for that instead.

## 3. Assign zones

A **zone** is a set of files with one owner. Each `[[lanes]]` table names a zone, its
coordinator's job and the files it owns. Match zones to package boundaries and keep a
package's tests with its code. Assign every code package to a zone.

- Use `path` for a single directory. For scattered files, use `path = "."` and list paths or
  patterns in `owns`. For a zone using `owns` or a root path, supply the repository's unit
  check identifiers in `jin_checks.unit` so Dan can render its role.
- List other zones the code needs in `deps`. Dan includes those dependencies in working
  folders without giving the agent ownership of them.
- Use top-level `orchestrator_owns` for files the orchestrator maintains and `lane_shared`
  for files that any zone may edit. Keep shared paths narrow.

## 4. Configure builds

Put environment variables that agents need under `[env]`. Keep build output out of Git.
For Rust, [the compiler wrapper](../bin/sccache-wt/sccache) shares cached work across
checkouts. For Swift, [the Xcode runner](../bin/swift-test-xcode) uses Xcode's build cache.
The [setup checker](../lib/dan/runtime/check_team/setup.py) lists the settings for each.

## 5. Make dependencies available

List files each request needs at the repository root in `[land] root_files`. Include the
project's build configuration, test configuration and rule files. A request folder can
contain only a subset of the repository, so check that a fresh folder can load its inputs.

## 6. Configure checks

Dan checks coding rules with [Tao](https://github.com/codedaptive/tao) using `tao.toml`
by default. Set `check_rules` in `[land]` for another rules file. A team with its own
compatible checker can set `check_command` in the same table.

[Jin](https://github.com/codedaptive/jin) selects tests by the files they compile or load.
Configure the product's runner in `jin.toml`. Dan's own [runner configuration](../jin.toml)
shows how to name the program and its test directories.

## 7. Declare the tests

Set `levels = ["zut", "zit", "rit"]` in `jin.toml`. Declare each test file with a
`codechi:test <level>` comment before its code. Check the plan with
`ccjin prove --level zut --plan`. Use `zut` in requests, `zit` in zones and `rit`
at landing. If the proof exits 5, repeat the same command once; a second exit 5 fails the gate with a `Work remains in <folder>. Run ccjin prove there until it no longer exits 5.` message.

## 8. Prepare the agents

The agent catalog is a collection of agent definitions, rules, skills and commands.
Prepare an entry for the product named by the manifest filename before setup. The
[setup code](../lib/dan/runtime/init/provision.py) shows where Dan looks for the catalog
generator and how it installs the product's files.
Dan uses [role templates](../roles/) to turn the manifest into instructions for each session.

The designer maintains the plan, the orchestrator assigns work and each coordinator manages
one zone. Give each assistant a unique `name`, an `agent` from the catalog and either a
working area (`tier`) or a dedicated folder (`home`). For example, add these entries for
the designer and the integrator who combines approved changes.

```toml
[[assistants]]
name = "Designer"
role = "designer"
agent = "repo-designer"
tier = "design"

[[assistants]]
name = "Integrator"
agent = "integration-builder"
tier = "integration"
```

A new landing team also gets a documentation agent if the manifest omits one.

## 9. Review permissions and tools

Agents run under your Claude Code account. Review the [hooks](../share/claude-hooks/) and
the folders the team can edit. Put `trust = false` above the first table to skip marking
launch folders as trusted in `~/.claude.json`. The Director's external `CLAUDE.md` include check
still runs and sets or clears its include approval even when trust is false.

The Model Context Protocol (MCP) lets an agent call tools supplied by other programs.
Dan passes [mcp.json](../mcp.json) to Claude Code. Its server list is empty by default.
To add servers for one team, set `mcp_extra` under `[v2]` to a configuration file or a list
of files. Use absolute paths. The [CodeGraph example](../share/mcp-codegraph.json)
shows how to expose code navigation tools such as `codegraph_explore` for source and
`codegraph_callers` for call sites.

For a new team, setup checks the global Claude Code permissions in `~/.claude/settings.json`.
It looks for the MOOT memory search tool, `moot_memory_search`, in `permissions.allow` and
checks that `permissions.ask` has no MOOT entries. Review those permissions before granting
the team access to a memory service.

## 10. Enable landing and preview setup

Update the existing `[land]` table. The following example assumes the product uses the
default Tao rules file. Keep any other root files the project needs.

```toml
[land]
enabled = true
v55 = true
history = "ccwuji"
jin = 2
root_files = ["jin.toml", "tao.toml"]
```

Wuji manages Git history. The integer `jin = 2` selects Jin 2.0 for this team.
Listing `jin.toml` makes the file available in request folders. A coordinator combines
finished work into a single commit called a squash. Add a review assistant for squashes
or set `approval = "scripted"` in this table for automated approval.

```sh
python3 bin/codeteam init "$manifest" --all-lanes --dry-run
```

Check the team folder, zones and proposed actions. Resolve any `would stop` line and
preview again. When the plan matches your intended setup, run it.

```sh
python3 bin/codeteam init "$manifest" --all-lanes
```

Setup installs the agents, renders roles, configures Wuji's branch guard and merge
attributes, sets up landing services and registers the team with herdr. It also writes the
team's `com.codeteam.dan.<manifest-stem>.login` and `.minute` launch agents in the user
LaunchAgents folder. Init does not load them; they take effect at the next login. The dry
run lists both files as `would write`. Setup leaves a new team halted while you check the
configuration.

## 11. Check and start the team

```sh
python3 bin/codeteam-check-team "$manifest"
```

Read each `FIX` line, correct the setting and repeat the check. Complete any actions
that setup printed under `still to run`. Exercise [one disposable work order](gate-change.md)
before starting the team. Keep that trial separate from your production repository.

```sh
python3 v2/bin/codeteam2 unhalt "$manifest"
python3 v2/bin/codeteam2 status "$manifest"
```

The first command clears the halt and starts the scheduler and standing agents.
The second shows sessions and waiting messages. For a team with a mirror and manifest,
the scheduler starts a branch sweep in the background at most once per hour; the sweep
job does not push branches. See [Run a team](../README.md#run-a-team) for sending work,
following messages and stopping the team.
