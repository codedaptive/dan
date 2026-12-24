# 0166: a team without MOOT keeps its decisions in one fixed-format file

- **Status:** accepted, built in zone runtime (seat-memory-verbs: `doors/decide_store_for.py`,
  `doors/decide_md_store.py`), not yet published.
- **Date:** 2026-12-18
- **Who decided:** Bob, 2026-12-17, through creator #35621 item 3. The designer wrote it into the spec, answering
  Orc-Dan #35985 (Kong's finding, through runtime #35983).

## What changed in the spec
- **§15 step 6, "No new MD files for decisions ...",** gains an amendment. On a team without the memory plugin,
  `codeteam decide` and `codeteam milestone` append fixed-format rows (date, kind, team, subject, text) to the team
  folder's `ledger/decisions.md`, and `codeteam decide --list <subject>` reads them back. Only those verbs write the
  file. A team with the memory plugin keeps its decisions in MOOT and never writes it; MOOT down there is still step 7.

## Why
- **Bob asked for it.** Creator #35621 item 3 (Bob 12-17): "with moot installed it files a moot fact (decision needed
  / decided / milestone status <team>); without moot it appends a fixed-format row to team/ledger/decisions.md, and
  'codeteam decide --list <subject>' reads either." His later word on this one case governs §15's general line.
- **MOOT is optional for a Dan team.** The charter's what-it-does 7 makes MOOT a mode, and §24 step 1 places the
  memory skill only when the plugin is present. §15 was written when every team had MOOT, so it gave a team without
  it nowhere to keep a decision.
- **It keeps §15's point.** Bob's complaint, quoted at the top of §15, is agents writing free-form MD files that they
  lose track of and contradict. A file that only two verbs append to, in one row format, read back by subject, is a
  store, not notes; and the seat texts name only the verbs (creator #35621 item 4).
- **Absent is not down.** The store is chosen by whether the memory plugin is installed (§24 step 1's test; runtime's
  `memory_plugin_installed`), never by whether MOOT answers. A team with MOOT writes nothing to the file while MOOT is
  down, so its decisions never split across two stores.

## Not changed here
- **Runtime's interface section** for `decide` and `milestone` is the docs seat's after runtime's squash lands (§26
  step 6).
