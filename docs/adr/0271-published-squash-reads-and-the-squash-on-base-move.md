# 0271: since-approval on a published change is refused, and a squash on the base owes its zone a move

- **Status:** accepted. Land builds the refusal under ff-vmn-since-approval-published. The squash-on-base trigger is
  already built (`dan.landing.moves.owed_published`, `squash_on_origin`).
- **Date:** 2026-12-25
- **Who decided:** the designer, on Orc-Dan #55510: decision needed since-approval-published (177c660b, from Kong's
  vmnkkuot#2), taking land's and Orc's option (a); and Kong's vmnkkuot#46, adopting what land built.

## What changed in the spec

1. **zone/docs/SPEC.md, the approval bullets.** `show CHANGE --since-approval` on a published change exits 5, prints
   no diff, and names the publish. `show CHANGE` without the flag still prints what landed.
2. **zone/docs/SPEC.md, the after-publish moves.** A zone to be moved whose branch lacks a zone squash the base
   holds also moves first, in an `after-publish` of its own, with or without a `PUBLISHED_FILE` row. A zone squash
   is a commit in `zone/<zone>..<base>` with `Wuji-Zone: <zone>` and `Wuji-Squash-Of:` and no
   `Wuji-Squash-Request:`. `owed_published` is the one list, in order: zones the record marks published, then zones
   with a row, then zones found only by their squash on the base.

## Why

- **Since-approval.** The flag asks what changed since Kong's approval. A published squash's approval is closed
  (`mark_approval_published`), and SPEC v5.5 §7 never approves, sends back or withdraws it again. Before this
  change the flag was silently ignored, and the whole landed diff printed as though it were the answer. A reader who
  asked a narrow question got a broad answer with no warning. Refusing, and pointing at the plain `show`, is honest
  and costs one more command.
- **Squash on the base.** A squash can reach the base outside the tool, for example in a hand hotfix or before
  `accept-positions` records it. Its zone branch then lacks it exactly as it would lack a recorded publish, and a
  plain move would rebase the zone's later work over its own published squash. Reading the trailers on the base
  catches that case without waiting for a row.

## Options not taken

- **(b) Honour the flag through the recorded `reviewed` commit.** That would show a diff against an approval that is
  no longer in force, and no step acts on it: a published squash takes only fix-forwards.
- **The PUBLISHED_FILE trigger alone.** It misses every squash that has no row yet.

## Not changed

- **vmnkkuot#48.** zone/docs/SPEC.md already says the raise path writes `"pending"` for zones whose moves had not
  started and `"failed-after-publish"` for the rest (ADR 0209 amendment 1). Kong read land's older copy.
