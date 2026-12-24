# 0174: a request folder's tool-check base is its zone merge-base

- **Status:** accepted. The code as built: the zone merge-base since e15d482e9, and the partner base under a partner
  merge since tool-check-base-partner-merge (5bf23920c, zone/land).
- **Date:** 2026-12-22
- **Who decided:** the designer (Designer-Dan, answering Orc-Dan #43000), on land's report (#42999) and Kong's and
  land's lead's recommendation.

## What changed in the spec

zone/docs/SPEC.md, `tool-check`'s rule file and base:
- In a request folder whose record has a `zone`, the base is the partner merge base `ccwuji status` reports when the
  partners are named; else the record's `base` or `zone_boundary` that heads a partner merge `zone/<zone>` lacks,
  refused when neither does or `ccwuji status` fails; else `git merge-base HEAD zone/<zone>`. The text said
  `zone_boundary` in every request folder.
- A record with no `zone` still takes its `zone_boundary`.
- The last fallback is `git merge-base HEAD <base>`, the manifest's base. The text named `<integration>`, a v5.4 tree,
  and v5.4 landing is gone (ADR 0172).

## Why

- **The base is the request's own start.** `zone_boundary` is written at the cut and at each join. When the zone
  moves under an open request, as every zone does after a publish (SPEC v5.5 §22 step 5), the recorded commit can stop
  being the request's start, and lines added since it are then charged wrongly. The merge-base is read from the live
  history, so it is the start in either case, and it is the same commit while the zone has not moved.
- **One definition (house rule 1).** The widen record already reads a request's history from the merge base of HEAD
  and the zone branch. tool-check now reads the same start.
- **No partner's code charged to the request.** Under a partner merge the zone merge-base would sit below the partner
  code (CorpusKit's 127 QueueKit errors), so the base is the recorded partner base, and an unclear pick refuses.
- **Days of use with no wrong pick reported.**
