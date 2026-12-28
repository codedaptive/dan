# 2078. Opt-in human review of agent-reported security concerns

- Date: 2026-12-28
- Decided by: Bob (the feature, via creator #18448, brief creator/security-review-policy-20261228.md); the designer
  wrote the spec and the reconciliation.

## What changed in the spec

New docs/design/SPEC-security-human-review-2026-12-28.md: a `[security] human_review` manifest option. When on,
every agent-reported security concern goes to a private review queue; only a human classifies it, authorizes work
and sets release impact; pending reports start no work and stop no release.

## Reconciliation

- zone/docs/SPEC.md's security fix-forward (`security_fix_forward`, SECURITY NOTE routing): kept for repositories
  that have not opted in; on an opted-in one it is replaced by the queue, and a fix request is made only from a human
  decision that authorizes work.
- ADR 0119 (release refuses open security findings): kept as built for every repository today. For opted-in ones the
  spec proposes that `release` refuses on an explicit human hold, not on pending reports; this is a proposal for
  Bob's review and changes no live release rule.

## Why

Agents report security concerns that are often expected behaviour, duplicates or ordinary bugs, and the automatic
fix-forward turns each into work. Bob wants a human to decide those, without a pending report stopping development.
