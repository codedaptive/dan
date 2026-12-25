# 0261: Carries follow rule 19, sets release at the close, and every zone head is mirrored

- **Status:** accepted.
  - Land built the touched-path refusal (set-carry-refuses-moved-path: 8bc944fd2, 765847c6e, cb3a3379c, joining
    after zone/land's replay). The affected-caller half, the release at the close and stays-released are land's next
    orders.
  - Loop built the mirror scope (zone/loop 72ef59356).
- **Date:** 2026-12-25
- **Who decided:** the designer, on creator #53106 and #53107 (from Bob's 12-24 rule 19 and 12-25 lifecycle) and
  Orc-Dan's decisions needed fca659a6 (carry-refuses-touched-path), fe19a751 (set-end-released-named-only) and
  c78e0636 (mirror-scope-replay-checkpoint).

## What changed in the spec

1. **§1 principle 7 and §5 step 1.** A Tao-check record carries over a zone move only when three things hold:
   - the own patch is byte-identical;
   - the move changed no path in the own diff of the request or of any unjoined set member;
   - `ccting affected` finds no reach either way.

   Otherwise tool-check runs again. An unreadable answer keeps nothing.
2. **§5 step 6.** No request, folder or request record is retained through integration, and one kept open is a
   defect.
3. **§17 step 8.**
   - A set releases each named request when that request closes at its zone push, and ends when the last one has
     closed. It no longer waits for publication.
   - Members still land together: the landing reads the commits' `Wuji-Request:` lines and the set's retired
     record.
   - A released request stays released. Only a new explicit `set` names it again, and a partial end records each
     request's outcome.
4. **§25 step 3 and the audit.**
   - The mirror copies local `zone-replay/` and `checkpoint/` refs beside the zone and request branches.
   - One zone-head test (`zone/`, `zone-replay/`, `checkpoint/`) lives in shared, and its present copies are
     repointed to it.

## Why

- **Rule 19 already answers the scope.** Bob's text is: "only what the two changes have in common runs again: the
  checks covering files both sides changed, or files one side changed that the other side's changes reach (ccting
  affected)". Principle 7 and §5 step 1 had carried a Tao-check record on patch identity alone, which ignores both
  halves. G1 already follows rule 19 (§5 step 2, ADR 0151), so a Tao-check record now carries under the same test.
  Kong's question about whether affected callers are in scope is settled by the rule's second clause; it needs no
  new ruling. Creator #53107 asks for the same thing: "for touched paths and affected callers".
- **A set that ends at publication keeps requests through integration.** Bob's 12-25 lifecycle closes a request at
  its zone push and forbids every integration wait (creator #52660, #53107). The partner links exist so that
  members compile together while they are worked on. Once a member has closed, its link serves nothing. Landing
  together is a property of the commits, which keep their `Wuji-Request:` lines, so it needs no open request.
- **A released request must not come back** (creator #53106). At Ting's graph-jobs-develop, a partial end refused
  three members, but the join then reattached a partner merge to a released request and conflicted. ADR 0176
  already limited an end to the requests it names. This adds that a release is final.
- **A replay or checkpoint ref is work a recovery may need.** Loop already mirrors them, and runtime's keep rule
  already protects them. Five copies of the same prefix test break house rule 1, so there is one, in shared.

## Options not taken

- **Carry on patch identity alone** (fca659a6 option b). That goes against rule 19, and a move can change a file
  the request depends on.
- **Touched paths now, affected callers later** (Orc-Dan's and land's first scope). Rule 19 names both halves, and
  creator asks for both. Land builds the second half as its next order. The spec states the rule, not the build
  order.
- **Keep the publication end with stays-released only** (fe19a751 option a as sent). That would still retain
  requests through integration, which creator #53107 forbids explicitly.
- **Narrow loop's mirror back** (c78e0636 option b). That would drop recovery copies of work Bob's lifecycle has
  just made permanent on the remote.
