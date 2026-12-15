# Contributing to Code Chi Dan

Open an issue to describe a problem or discuss a design change. For a fix, open a pull request
with the change and the tests that exercise it. Dan uses the [MIT license](LICENSE).

## Report a problem

Include the Dan commit you used, the command you ran, the output and what you expected.
For setup or landing problems, include a small manifest that reproduces the behavior. Start
with the [two-zone example](docs/examples/two-zone.toml) and remove private paths, tokens and
account details. For a documentation error, link the page and identify the step that differs
from the program.

Report security issues privately through GitHub's
[Report a vulnerability](https://github.com/codedaptive/dan/security/advisories/new) form
or email <security@codedaptive.com>. Agents can run commands with the privileges of the
person who starts them.

## Work in an isolated checkout

Follow the [installation instructions](README.md#install). Dan runs from source.
Use your own checkout and a disposable repository for changes that move branches, start
sessions or install hooks. The [first run](README.md#first-run) shows how to preview setup.
Keep running teams and their manifests out of experiments.

## Choose where the change belongs

- Put Python packages under [lib/dan/](lib/dan/). Keep command and hook entry points in
  [bin/](bin/) and [share/claude-hooks/](share/claude-hooks/). The [agent guide](AI_START_HERE.md)
  maps commands to packages.
- Declare each package's `KIND` in its `__init__.py`. Follow the
  [import rules](lib/dan/layers.py). Put decisions in the logic packages and connect them
  to external tools in [program](lib/dan/program/).
- Update the package's `CONDITIONS.md` with the behavior and the test that checks it.
  Describe what the code does and why the behavior matters.
- Use [fakes](lib/dan/fakes/) for unit tests that need a clock, a file system or a process.
  Use [contract tests](lib/dan/contracts/) to check that real and fake implementations agree.
  Exercise command-line behavior in [program tests](tests/program/).

## Check and submit

Use Jin 2.0 from the root of your worktree. The repository's [Jin configuration](jin.toml)
defines the test runner and the directories it searches.

| Command | Purpose |
|---|---|
| `cjin prove --plan` | Preview which tests the change affects and why. |
| `cjin prove` | Run the selected tests. |
| `cjin show` | Inspect the results. |

If the change affects a rule that allows work to advance, exercise it through
[the landing commands](docs/gate-change.md) on a disposable team. Include a case the rule
should refuse and one it should accept.

In the pull request, describe the behavior, explain the change and say how you checked it.
Keep the discussion focused on the work and treat other contributors with respect.
