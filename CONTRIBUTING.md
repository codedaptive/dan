# Contributing to Code Chi Dan

Thank you for your interest in Dan. This document explains how to contribute.

The short version: open an issue to report a problem or propose an idea, or open a pull request with a change and
its tests.

> **License:** Dan is MIT licensed ([`LICENSE`](LICENSE)).

---

## Issues: tell us what you know

If setup made something it should not have, an agent was started or stopped when it should not have been, or a
landing moved a branch it should not have, open an issue and tell us. You do not need a fix in hand.

A good issue has:

- the commit of Dan you ran;
- the smallest manifest that shows it ([`docs/examples/two-zone.toml`](docs/examples/two-zone.toml) is a place to
  start);
- the command you ran and what it printed;
- what you expected.

A document that disagrees with the program is a bug too. Say which page and which command.

Do not put a security problem in a public issue. See [Reporting security issues](#reporting-security-issues).

---

## Pull requests

Keep a change focused, include its tests, and say what it does and why. For a large change, open an issue first to
check the direction.

### Build and test

You need macOS, git, Python 3.11 or later, and Claude Code. There is nothing to build: the scripts run from the
clone.

| Purpose | Command |
|---|---|
| The runtime's unit tests | `ccjin run v2-tests` |
| One runtime test | `ccjin run -- python3 -m pytest -q v2/tests/test_v2.py -k <name>` |
| `bin/codeteam` still parses | `python3 -m py_compile bin/codeteam` |
| `bin/codeteam`'s shell tests (slow; makes git worktrees in a scratch folder) | `ccjin run tests-run-sh` |

Start with the smallest test that proves your change, then widen.

Never test against a team that is running. Use a throwaway team, like the one in the README's
[First run](README.md#first-run), and remove it after.

### What a change is held to

- **In `bin/land_v55/`, one public symbol per file,** named for it.
- **Comments say what the code does now** and why, not what it used to do.
- **A unit test uses no network, real service or timing.** A test that needs one of those is not a unit test.

[`AI_START_HERE.md`](AI_START_HERE.md) says where each part of the code lives.

---

## Reporting security issues

**Do not report security-sensitive issues in public.**

Dan starts agents that edit files and run commands with the privileges of the person who starts it. A security
problem disclosed in a public issue is disclosed to everyone before it can be fixed.

> **Security contact:** report privately through GitHub's
> [Report a vulnerability](https://github.com/codedaptive/dan/security/advisories/new) form, or email
> <security@codedaptive.com>.

---

## A note on conduct

Engage in good faith, assume good faith in others, and keep discussion focused on the work. That covers it.
