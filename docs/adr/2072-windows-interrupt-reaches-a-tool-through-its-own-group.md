# 2072: On Windows an interrupt reaches a tool through a group it leads

Date: 2026-12-28. Decided by: the designer, decision win-signal-forward option A (shared #16376, Orc-Dan2x #16379).
Recorded by the designer.

## What changed

`Proc.start_job` takes `new_group=False`. With `True`, the child leads its own process group: on POSIX its own group,
and on Windows `CREATE_NEW_PROCESS_GROUP`, where an interrupt to it goes as `CTRL_BREAK_EVENT`. The build queue's slot
and xcodebuild watch pass `True`, so SPEC-build-job-exit's interrupt still reaches the tool on Windows. Every other
caller keeps the default. zone/docs/SPEC.md and SPEC-build-job-exit step 2 carry the promise.

## Why

Windows delivers a console control event only to a group the child leads, so the slot's INT never reached the tool.
Setting the flag on every Windows `start_job` (option B) would change Ctrl+C for every other caller. Turning it on only
where an interrupt has to be forwarded keeps everyone else unchanged.
