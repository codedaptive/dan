# 0233: A published squash is found from the landing records, never from a squash ref

- **Status:** accepted, not built, for one command. `codeteam-land show <change>` on a published change ID refuses on
  Dan 1.x as on 2.x (Orc-Dan #49074). `cmd_show` (`approval/inspect.py:22`) resolves only through
  `resolve_revision` and `squash_by_change` (`wujiflow/revisions.py:15-39`), which read the squash refs. Once the
  publish has removed the ref, it raises `change <id> names 0 squashes at refs/wuji/squash/, not one`. Land's
  docs-lookup-published-row adds the published-row fallback to `show`. The status this ADR first had, "Dan 1.x already
  complies", missed that call. The rest still holds, as land's preflight (Coord-land #49060, zone/land 6634ef3d4)
  found. No other step after G8 resolves a published commit through a ref:
  - the docs job and the docs-landed row take it from the publish record (`documents/queue.py:28-40`);
  - the docs review uses the job's persisted commit (`scheduler/runtime_docs_review.py:39`);
  - no code writes an ADR status line;
  - `docs_seat_commit` reads the message of the commit the record already named, to find its own source range. That
    is a read of that commit, not a lookup of which commit was published.

  The one ref read, `docs-land`'s `request_squash_ref`, is before publication and outside this rule. The prefix lookup
  `published_change` serves the findings, fix-forward and review commands, which take a typed key, and no docs step.
  The case came from Dan 2.x (#49017).
- **Date:** 2026-12-24
- **Who decided:** the designer, on creator's BUG #49027, from Dan 2.x #49017, where the docs lookup lost the squash ref
  after publication.

## What changed in the spec

SPEC v5.5 §26 step 1 gains one bullet. Every step after G8 that needs a published squash's commit takes it from the
persisted records: the docs job's `commit`, or else the published row naming the change ID. The match is exact, on
the whole change ID. No commit, or more than one, is refused with exit 5, naming the change ID and each commit found,
and nothing is written. Nothing is resolved from a squash ref, a branch tip or a commit message.

## Why

- **The ref is the wrong record after a publish.** `refs/wuji/squash/<zone>` names the zone's squash that is out. A
  publish moves it to the next squash or clears it (`clear_void_squash_ref`). A lookup by change ID through the ref
  then finds the next squash, or nothing. That is what Dan 2.x's docs lookup hit.
- **The records already hold the answer.** G8 writes each published row, and the docs job names the change ID and
  its commit (§26 step 1). Reading those is exact and does not depend on where a ref has moved since.
- **Ambiguity is refused, not resolved.** A prefix, a jj-era row and a hotfix row named by sha can each match more
  than one record. A docs commit written against the wrong squash would follow the wrong code. A refusal that names
  what it found costs one look by the seat.
