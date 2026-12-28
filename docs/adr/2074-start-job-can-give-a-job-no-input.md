# 2074. start_job can give a job no input

- Date: 2026-12-28
- Decided by: Designer-Dan2x, on the build queue slot's tool reading the terminal

## What changed in the spec

`zone/docs/SPEC.md`, the `dan.ports.proc.Proc` section: `start_job(..., stdin_null=False)` inherits stdin by default;
`stdin_null=True` (or a log) gives the job the null device as stdin, so a read gets end-of-file at once. The fake
records `stdin_null`. The build queue slot passes it for its tool.

## Why

A slot's tool runs in its own process group. On POSIX a tool in a background group that reads the terminal is stopped
by SIGTTIN and the slot hangs. Giving it no input ends the read at once instead. The default stays inheriting, so no
other caller changes.
