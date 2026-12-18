# 2002: Jin zones follow the kits

- **Status:** deferred to after 2.0 by ADR 2003. The map did not land; `jin.toml` keeps its four zones.
- **Date:** 2026-12-17
- **Who decided:** creator, 2026-12-17 (dan-2x #55), on the designer's map (dan-2x #52).

## What changed in the spec
- **New §9 of `docs/design/SPEC-dan-2x-herdr-core.md`:** one Jin zone per kit. A tool interface is a zone holding its
  port, adapter, fake and contract suite. A logic kit is a zone with its input port. `model` and each pure kit are
  zones. The contract suites' fixtures sit in `program`, and all test helpers in `testing`, since both join several
  kits. `cjin init` places the test files.
- **A new kit brings its zone:** the request that adds a tool interface or a kit names its zone line, and orc adds it
  to `jin.toml` in a request that lands with it.
- §1 now points at §8 for the switch.

## Why
- One zone, `dan`, held all of `lib/dan` and 540 listed test paths. Under Jin 2 a ZIT covers its whole zone, so a
  change to one port planned 85 test files (creator, #50).
- The layers already let code import only downward. Zones cut on the same lines can be tested apart, and a unit test
  then proves one kit, as the house design rule asks.
- The first map put each contract fixture in its port's zone and each kit's test helpers in the kit's zone. `cjin
  init` then found two-way use, since those files join several kits (Orc-Dan2x, dan-2x #61), so they moved to
  `program` and `testing`. Its other merge advice came from uses Ting bound by name only; no import makes them.
- A second run found that `lib/dan/program` and `v2/codeteam2` import each other (`program/session.py` imports
  `codeteam2`, and `codeteam2/program.py` imports `dan.program.session`), so the loop's program joined the `program`
  zone (Orc-Dan2x, dan-2x #65). Both are composition roots.
