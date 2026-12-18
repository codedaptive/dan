# 2001: Dan 2.x runs on herdr-core

- **Status:** accepted. Step 1 (the terminals port) is ordered; steps 2 to 9 are the plan.
- **Date:** 2026-12-17
- **Who decided:** Bob, 2026-12-17, through creator (dan-2x #4 and #14). The designer folded creator's draft
  (`~/dev_docs/code-chi.ai/work/DRAFT-SPEC-dan-2x-herdr-core-2026-12-17.md`) into the spec, with the four corrections
  below agreed by creator (#13, #14).

## What changed in the spec
- **New spec, `docs/design/SPEC-dan-2x-herdr-core.md`:** Dan 2.x starts, watches, messages and stops its agents through
  herdr-core (`hc`), not Herdr TUI and tmux. Branch flow v5.5, the gates, Jin calls and Wuji calls do not change.
- **The Herdr app is part of 2.0** (Bob, 2026-12-17), and so are **helpers in other harnesses** (Bob, 2026-12-17).
- **The four corrections to the draft:**
  1. hc has no method for spaces or tabs. Dan lays out the Herdr app with the labels `herdr.space` and `herdr.tab` at
     `terminal.run`, next to its own `dan.team`, `dan.zone` and `dan.seat` (spec §5). This comes from the app's guide
     and has not yet been seen in a running app; step 5 proves it.
  2. The working, blocked and done states had not been seen in a real turn. Step 1 is done only when its contract
     tests show every state against a real hc, reported by a small status script (spec §6, step 1). Whether Claude
     Code and Codex report them in a real turn is a one-time observation creator makes by hand and records in spec
     §2: no test Jin proves starts a model or reads an API token (creator, dan-2x #30).
  3. The version floor is hc 0.1.23, protocol generation 1 (spec §5).
  4. The terminals port lives beside the panes port. No caller moves in step 1, and the panes port stays until step
     8 (spec §6).

## Why
- 1.x learns an agent's state by reading its screen and delivers mail by typing into a pane. That needs the screen
  readers, the typing refusals and the pane repair code, and those are the parts of 1.x that are hardest to patch.
  hc reports status, turns and exits as events, and delivers text without overwriting a person's draft, so that code
  can be retired.
- One adapter on hc's socket keeps one path, which is what makes 2.x easier to patch than 1.x (Bob, 2026-12-15).
