# 2009: zone, request and integration folders register as Ting overlays; no index copy

- **Status:** accepted, built (abd886601)
- **Date:** 2026-12-20
- **Supersedes:** ADR 0145
- **Who decided:** creator built it (abd886601, Ting-Creator #35829, land ting-register-first). The designer
  settled the spec on Kong's #1037 (Orc-Dan2x #1039), with no new question for Bob.

## What changed in the spec
- **SPEC v5.5 §14 item 3:** the paragraph on copying the team checkout's whole Ting index by SQLite backup is cut.
  Land registers each folder with Ting as an overlay over the clone's index. It runs `ccting init` only when the
  clone has no index.
- **SPEC v5.5, the order each ZWT and RWT is made in:** the last step is the Ting registration, not a seed.

## Why
Creator moved land to registration first (abd886601), and the spec then stated both ways. One way now
stands, and it is the one the code runs.
