# 0176: a set releases only the requests it names

- **Status:** accepted. Land's set-end-named-only filters the three release sites (folders/sets.py, publication's
  end_published_set, the set command's rename) to the set's named requests.
- **Date:** 2026-12-22
- **Who decided:** the designer (Designer-Dan, answering Orc-Dan #43018), on creator's order (#41492 item 2, from Jin
  #41382) and land's report (#43015). It replaces the designer's own line in ADR 0171.

## What changed in the spec

SPEC v5.5 §17 step 8:
- **The end.** Ending a set takes off every partner merge of each request the set names, and of no other request.
  ADR 0171 said every partner merge in the released zones.
- **Naming the set again without a zone.** Only the requests the set names in that zone come off their partners.
- **A member's publish.** It releases the open requests the set names in the other members' zones, not every open
  request there.

## Why

- **ADR 0171's premise was half right.** Every partner merge comes from a named set (step 2), but not always from the
  set that is ending. A request in a member zone can sit under another set, or predate step 2's refusal. This set's
  end says nothing about what that request needs.
- **Lost work had a cost.** At Jin, `set --end` released every request cut `--with` in the set's zones, named or
  not; about seven folders lost their partners and creator re-joined them by hand (#41382). Moot lost a QueueKit
  partner the same way (creator #26358).
- **No false release, no false hold.** A named request is still released in full, so no set's end leaves a partner
  merge that would carry partner code onto its zone. An unnamed one keeps what its own cut gave it.
