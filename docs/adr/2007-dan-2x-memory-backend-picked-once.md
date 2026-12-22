# 2007: Dan 2.x picks a team's memory backend once, and keeps it

- **Status:** built in otmsurosnzkrrrslwyxwqxonrkxrrkpn.
- **Date:** 2026-12-18
- **Who decided:** The designer, on Kong's spec finding on the orc squash (dan-2x #555), passed on by Orc-Dan2x
  (#556). §10.4's default was already the designer's call (ADR 2004). This ADR fills a gap in it.

## What changed in the spec
- §10.4 of `docs/design/SPEC-dan-2x-herdr-core.md`: with no `[memory]` key, the backend is picked once, the first
  time a Dan program needs the team's memory. The pick is written to `<team home>/ledger/memory-backend` and read
  from there after that. A key, when set, always wins.
- §10.7 item 2: a team with no key keeps its first pick after the memory plugin is installed or removed.

## Why
- **A pick on each read splits the record.** §10.4 picked moot when the memory plugin was installed, but did not
  say when that test runs. If it ran on each read, installing the plugin mid-run would send new decisions to moot
  while the earlier ones stayed in the files. That is the double record ADR 2004 ends. §10.4 already said nothing
  switches backend on its own; this says how.
- **The team folder, not the manifest.** The manifest is the team's setup, and no Dan program writes it. A file
  beside the files adapter's records keeps the pick with the team.
- **At first use, not only at `init`.** A team moving from 1.x is stopped and started again at the switch (§8), not
  set up again, so `init` may never run for it. The first program that needs the memory makes the pick, whichever
  program that is.
- **Created, never replaced.** Two programs that pick at the same moment keep the first answer, so a race cannot
  leave two backends in use.
- **The same plugin test as §24.1.** `init` already reads Claude Code's plugin record to place the memory skill, so
  there is still only one test for whether the plugin is installed.
