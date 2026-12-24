# 0194: Cargo work is quick only on evidence

- **Status:** accepted. Buildq's cargo-check-gated builds it, or a companion fix coordinated with it. It reports the
  commit, the deployment, and throughput before and after on comparable normal work, before anyone proposes an
  allocation change.
- **Date:** 2026-12-23
- **Who decided:** Bob, confirming the scope via creator #44349, after creator #44342 to #44344 and #44343. The
  designer wrote the lines.

## What changed in the spec

**zone/docs/build-queue.md, the quick lane.**
- A job is quick only when it has at least 3 recorded runs with a median wall time under 60 s.
- A cargo slot build is no longer quick just for being Cargo work. With no such history, `cargo check`, `c` and
  `clippy` included, it is scheduled normally under its ticket, with the jobs-per-slot setting it inherits.
- Every compile on Tao's and Make's paths takes one ticket per compile tree, with no nested wait.
- The budgets, the load policy, the team guarantee, the shared pool, the quick lane's size, the class shares and the
  Jin rules do not change.

## Why

At 07:36 on 12-23, Zeta ran at load 168 on 18 cores while the main budget was 4 of 14 used. 9 of the 11 cargo
processes were ungated checks. Gating them alone would not have been enough. The quick rule granted every cargo slot
build quick status outside the budget, so heavy workspace checks would have run outside it under a new name. Quick is
now measured, not assumed.
