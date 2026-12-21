# 2008: an unknown Jin prove level is a tool fault, exit 4

- **Status:** accepted.
- **Date:** 2026-12-20
- **Who decided:** The designer, on the docs seat's finding ksmyzylv#3, passed on by Orc-Dan2x (#809, #873).

## What changed in the spec
- SPEC v5.5 §4, the join's G1 "Under Jin 2.0": exit 3 stays Jin's refusal, the hard error. A prove with a level
  that is not in `jin.toml` gets exit 4, with `fault.reason` `unknown-level`, a `slower_path` and a refusal naming
  the level.

## Why
- Installed Jin 2.0.15 answers this way, and Dan's fake (`lib/dan/fakes/ccjin.py`) and contract test already follow
  it (shared 40d37ab46). ADR 0156 called exit 3 the only hard error. That remains true for a refusal; the level
  case is a different answer and was not covered.
- No caller passes a bad level. The readers of exit 3 outside shared are on the next version's list.
