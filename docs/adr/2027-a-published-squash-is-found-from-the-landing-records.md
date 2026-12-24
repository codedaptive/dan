# 2027: a published squash is found from the landing records, never from a squash ref

- **Status:** accepted. Land's port-1x-show-published (port of Dan 1.x a6a7cbe32) builds `show`'s fallback.
- **Date:** 2026-12-24
- **Who decided:** the designer, porting Dan 1.x ADR 0233 (creator's BUG #49027, from Dan 2.x #49017). The two 2.x
  calls were made on Coord-land #5443 (Kong's check).

## What changed in the spec

SPEC-branch-flow-v5.5 §26 step 1 gains one bullet:
- every step after G8 that needs a published squash's commit takes it from the docs job's `commit` or the published
  row naming the change ID, never from a squash ref, a branch tip or a commit message;
- `codeteam-land show <change>` falls back to the published row once no squash ref names the change, and prints the
  row's `landed` merge against its first parent;
- the match is exact, on the whole change ID. No commit, or more than one, is refused with exit 5, naming what was
  found;
- `show --since-approval` on a published change refuses with exit 5 and one line, `published; no approval diff`.

## Why

- **The ref is the wrong record after a publish.** A publish moves the zone's squash ref to the next squash or clears
  it, so a lookup through it names the next squash, or nothing. Dan 2.x's docs lookup hit this first (#49017).
- **The records already hold the answer.** G8 writes each published row, and the docs job names the change and its
  commit.
- **The whole ID, because a prefix can name two rows.** A docs commit or a review written against the wrong squash
  would follow the wrong code. The review-after commands take a typed key and refuse an ambiguous prefix, so they keep
  their prefix lookup.
- **A refusal beats a wrong answer for `--since-approval`.** The approved form promises only what changed since
  approval (zone SPEC, `show`). 1.x printed the whole landed diff and exited 0 there, which a reviewer would read as
  the change since approval. One line saying there is no approval diff costs a reviewer one look.

## Options not taken

- **Keep 1.x's whole-diff answer for `--since-approval`.** It shows more than the form promises, under a name that
  says less.
- **Accept a unique prefix in `show`'s fallback.** The answer would depend on how many rows share the prefix that day.
