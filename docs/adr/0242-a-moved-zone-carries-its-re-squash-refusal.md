# 0242: A moved zone carries its re-squash refusal; a mixed commit is the coordinator's to settle

- **Status:** accepted.
- **Date:** 2026-12-24
- **Who decided:** the designer, on Coord-shared #50117 (xvvklnup#35, shared's ff-wujiflow-trailer 205082bec).

## What changed in the spec

zone/docs/SPEC.md, `ZoneMove`: `error` may also be set when `status` is `"moved"`. That happens when the zone moved
but its squash could not be remade, so the squash stays `"pending"` at the commit already out. One case is a zone
commit that holds both a carried and a held-back `Wuji-Request`, which `ccwuji squash --without` cannot split. The
refusal names both. The coordinator settles that commit: it holds back the commit's other requests too, or splits the
commit and joins it again.

## Why

- **The zone did move.** After-publish moved it, and only the re-squash was refused. `"refused"` means ccwuji did not
  move the zone. The landing records that as `refused@<key>` and moves the zone again at a later pass, so the mixed
  commit would be refused at every pass. `"moved"` with the squash `"pending"` is the true state. The landing already
  prints it that way: `moved; the squash is pending: <error>` (`lib/dan/landing/moves/advance.py`, the moved branch
  of `_kept_value`).
- **The text matches the code, not the other way round.** `_resquash` in `lib/dan/wujiflow/moves.py` already answers
  so. The SPEC line saying `error` is None for every moved zone was the gap.
- **No tool can split the commit.** A commit is held back or carried whole. Sending it to `squash --without` would
  drop the carried request's work from the squash, or publish the held-back request's work early. So the refusal
  stands, and the coordinator, who knows why the request is held, picks how to settle it.

## Not changed

A `Doc-Level:` line after the Wuji trailers may be dropped with the hook trailers there. No writer puts one there:
`with_doc_levels` writes the levels into the caller text, before ccwuji adds its trailers.
