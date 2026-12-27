# 2054: Landing plans through zonetool's root_plan

Date: 2026-12-27. Decided by: the designer, on zonetool's and land's hand-backs (zxuslpyu#1, kuxwulmv#13 and #14).

## What changed in the spec

The landing tool's step folders and repo-test planning take their roots from `land_zone().root_plan`, which resolves
each owned root to its real path, so a symlinked leg and its target plan one step. Land's own copies
(`_holds_group_tests`, `_repo_pytest_files`) are deleted. The docs seat wrote the interface entry.

## Why

One function in the lowest kit that covers all callers (house rule 1): two planners resolving roots differently
planned a symlinked root twice.
