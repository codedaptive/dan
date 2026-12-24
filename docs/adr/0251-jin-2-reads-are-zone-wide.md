# 0251: A Jin 2.0 proof read is zone-wide

- **Status:** accepted. zonetool's reads already ask zone-wide.
- **Date:** 2026-12-24
- **Who decided:** the designer, on zonetool #50652 (severity 1) and Kong, via Orc-Dan #50687.

## What changed in the spec

zone/docs/SPEC.md, "Reading the proof" and the budget paragraph: on a Jin 2.0 team, `test-status`, `covered`,
`commit-record` and `job submit`'s proven reading ask for the session's zone at the level (the lane's zone on an owns
lane), and every check Jin holds for that zone counts. A lane's `jin_checks` ids, and the orc zone's
`orchestrator_jin_checks`, narrow no read, and the "lists no checks" refusals built on those ids go. A lane entry
with `jin_checks` and no `name` is still refused, exit 2 with no ccjin call.

## Why

- **Jin cannot narrow below a zone.** `ccjin proven` takes only `--level` and `--zone` (cjin 2.0.17). There is no id
  to pass, so a lane-scoped promise could not be kept.
- **The id lists were Jin 1 machinery.** ADRs 0033 and 0042 made a lane's `jin_checks` the way to name its checks to
  `ccjin status` and `ccjin run`, which Jin 2.0 removed (SPEC v5.5 §1). zone/docs/SPEC.md already says the Jin 1 steps
  hold for no team.
- **Waiting would hold a severity-1 finding** for a Jin filter nobody has asked Jin to build.
- **The nameless refusal stays** because the entry is a manifest error, and refusing it costs no ccjin call.

## Not decided here

Whether the `jin_checks` and `orchestrator_jin_checks` manifest keys are removed now that no read uses them. That is
team setup (runtime's `sync_lanes` and the manifests), and it waits on Bob's answer on backward compatibility.
