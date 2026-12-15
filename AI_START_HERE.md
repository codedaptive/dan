# Agent guide to Code Chi Dan

Dan coordinates coding agents in a Git repository. A **zone** is the part of the repository a
coordinator owns. Each request has its own Git worktree. Dan joins completed requests in a zone,
combines them into one commit for approval and lands approved commits on an integration branch.
The [README](README.md) walks through setup and publication.

## Protect running teams

Running teams load code from the live checkout of `main`. A change to a running team's manifest
also changes that team's behavior. Work in your assigned checkout and use a disposable team for
experiments. Keep its repository, remote, manifest and working folders separate from live teams.

## Find the contract

Start with the [branch flow specification](docs/design/SPEC-branch-flow-v5.5.md) for the rules
that move work between branches. [Architecture decision records](docs/adr/) explain the choices.
The [interface guides](docs/interfaces/) describe what each part provides to the others.

Read the affected package's `CONDITIONS.md` before editing it. Each entry pairs a behavior with
the test that exercises it. Start at the command below and follow the imports into [lib/dan/](lib/dan/).

| Task | Entry point | Packages under `lib/dan/` |
|---|---|---|
| Read a manifest, create a team or render roles | [codeteam](bin/codeteam) | [manifest](lib/dan/manifest/), [runtime](lib/dan/runtime/), [team](lib/dan/team/) |
| Start sessions and deliver messages | [codeteam2](v2/bin/codeteam2) | [cli](lib/dan/cli/), [scheduler](lib/dan/scheduler/), [patrol](lib/dan/patrol/) |
| Manage worktrees, joins, approvals and publication | [codeteam-land](bin/codeteam-land) | [landing](lib/dan/landing/), [wujiflow](lib/dan/wujiflow/), [integration](lib/dan/integration/) |
| Run zone checks and schedule builds | [zone-tool](bin/zone-tool), [codeteam-buildq](bin/codeteam-buildq) | [zone](lib/dan/zone/), [buildq](lib/dan/buildq/), [jin](lib/dan/jin/) |
| Enforce file ownership and record reviews | [Claude Code hooks](share/claude-hooks/) | [hooks](lib/dan/hooks/), [program](lib/dan/program/) |

## Follow the dependencies

A **port** is an interface for something outside the program, such as Git, a clock or a file.
The [ports](lib/dan/ports/) declare these interfaces. [Adapters](lib/dan/adapters/) call real
tools, and [fakes](lib/dan/fakes/) provide controlled substitutes in tests.
[Program modules](lib/dan/program/) connect them to the code that makes decisions.

For example, follow a join from the [landing parser](lib/dan/landing/main/cli.py) to the
[join operation](lib/dan/landing/folders/join.py) and the [Jin check](lib/dan/landing/checks/proof.py).
The [publication check](lib/dan/landing/publication/gate.py) verifies the exact integration commit
before Wuji moves the base. The [layer rules](lib/dan/layers.py) define which packages may
import one another.

## Check your work

From the changed worktree, use Jin 2.0 to inspect the selection, run the affected tests and read
the results.

```sh
cjin prove --plan
cjin prove
cjin show
```

If Jin cannot select tests, address the cause it reports before continuing. For changes to a
landing decision, follow [Checking a landing rule](docs/gate-change.md). See
[Contributing](CONTRIBUTING.md) for test placement and pull requests.
