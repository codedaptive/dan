# 2058: The status-line metrics folder defaults under the user's state folder

Date: 2026-12-27. Decided by: Bob (approved through creator #14659); recorded by the designer for set
metrics-dir-default, on Kong's finding that it had no record.

## What changed

The deck spec (`lib/dan/deck/SPEC.md`, `metrics_dir`) now says the status-line logs default to
`$HOME/.local/state/ccdan/statusline`. It replaces `~/devlop/ddfactory/control/gauntlet/statusline`.

- When `CLAUDE_METRICS_DIR` is set and not empty, it overrides the default. An empty value means the default.
- A value starting `~user` resolves through the caller's own home lookup.
- `dan.paths.metrics_dir` is the one Python home of the rule. The hooks, the deck and the runtime call it.
- The status line is a shell script, so it holds the default as a literal. A runtime test pins that literal equal
  to `dan.paths.metrics_dir`.

## Why

The old default was a folder in one machine's private factory tree, so every other install had no default it could
use. A per-user state folder works on any install.
