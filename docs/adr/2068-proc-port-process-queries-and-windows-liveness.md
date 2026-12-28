# 2068: The process port's queries, and liveness on Windows

Date: 2026-12-28. Decided by: the designer, decision proc-alive-windows option (a) (Orc-Dan2x #15910, on shared's
win-proc-port and Kong's severity 2); recorded by the designer.

## What changed

zone/docs/SPEC.md's process-liveness section makes the fallback per platform. On POSIX it is the kill-zero probe. On
Windows it is the adapter's platform query, and `signal(pid, 0)` there checks liveness through `pid_alive` and sends
nothing. The section also promises the port's four read-only queries: `command`, `cwd`, `children` and `find`. The
adapter's `windows=` constructor argument is wiring and gets no promise.

## Why

Windows has no signal 0, so a spec that names only kill-zero cannot be met there. Naming each platform's answer keeps
one liveness rule with two implementations behind the same port (house rule 3). The four queries are called from
other lanes, so they need written promises. How the program builds the adapter is not one of them (ADR 2064
amendment 1).
