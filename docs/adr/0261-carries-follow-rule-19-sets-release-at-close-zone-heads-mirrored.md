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

## Amendment 1 (2026-12-25): what a ccting answer can be trusted for, and the integration branch in the mirror

- **Who decided:** the designer, taking land's pick on Coord-land #53134 with one rider, and loop's pick on
  Coord-loop #53178 (creator #53155: "Classify separately in patrol, no legacy pushes").
- **Readable ccting answers (§5 step 1).**
  - An answer is unreadable when any of these hold: a nonzero exit, unparsable JSON, a stale index, a call file
    that is not indexed, or an unresolved reference naming a module or path inside the repository.
  - `complete: false` because of references outside the repository alone is readable.
  - *Why:* ccting reports `complete: false` on nearly every Python answer, from stdlib and third-party imports.
    Treating that as unreadable would rerun the check on every join, which is the rerun-always rule 19 removed. An
    outside name cannot hide a reach between two repository files. An unresolved name inside the repository can, so
    land's pick gains that rider.
- **The mirror under v5.5 (§25 step 3).**
  - It copies `integration`, and it pushes no `lane/*` and no `exchange`.
  - The existing `refs/backup/lane/*` copies stay, listed apart by patrol as legacy, and Dan deletes none.
  - *Why:* a landing in flight exists only on `integration` until G8, so its copy is recovery data. Lane and
    exchange heads are v5.4's and carry no live work under v5.5. Deleting the old copies is not authorized:
    creator's no-backward-compatibility wording preserves data.

## Amendment 2 (2026-12-25): when the audit lists the integration branch

- **Who decided:** the designer, on Orc-Dan's decision needed 82d7b999 (patrol-integration-line, from runtime
  #53437). Runtime's `branch_leftovers` filters `integration` out, so loop's integration line in patrol's BRANCHES
  section never prints.
- **What changed (§25 step 3, the audit).** `integration` is listed by the zone-head rule and no other:
  - never as a leftover, as stray or as `sweep due`;
  - a rewritten `refs/backup/integration` copy is not listed;
  - it is listed as unmirrored only when the mirror holds no copy after a mirror run that recorded success.
- **Why.** The audit "lists only real gaps in the mirror", and amendment 1 made `integration` a mirrored branch. Like
  a zone head, it is rewritten by design: every landing moves it, and every failed step sends it back to origin
  (§8). So the only real gap is a missing copy.
- **Options not taken.**
  - *Also list it when it is ahead of the base with no landing in progress* (Orc's option a, second half). That
    describes the state of a landing, not a gap in the mirror. It belongs to the landing's own report, and it would
    mix two owners in one line.
  - *Always print one status line* (option b). That goes against "only real gaps": the line would ask nothing of
    anyone on every patrol.
  - *Drop the line* (option c). That would hide the one real gap, a missing recovery copy of a landing in flight.

## Amendment 3 (2026-12-25): a bare count and a cut list are unreadable; one carry line per file

- **Who decided:** the designer, on Orc-Dan's decision needed d63fff2a (carry-ting-answer-gaps, #54111), from land's
  carry-affected-callers (zone/land 5ed8d4ca2, Coord-land #54110). It takes Orc's and land's pick (a).
- **What changed (§5 step 1).**
  - A nonzero not-indexed count that names no file is unreadable, since no file of the call can be ruled out.
  - An unresolved list cut to `+N more` is unreadable, since a hidden entry may be inside the repository.
  - The join writes one carry line per file: the file, each direction's call, and its result.
- **Why.**
  - *Missing evidence never carries* (§28 step 1). Amendment 1 made in-repository names the test. A count with no
    names, or a list with its tail cut off, cannot pass that test. Reading either as "no reach" would carry a check
    over exactly the case it cannot see.
  - *The cost is time, not correctness.* While ccting 1.1.8 lists in-repository Python modules as unresolved, most
    carries are turned down and tool-check runs again, at about 11 s a call. Rule 19 allows a rerun whenever the
    answer cannot rule one out. The fix belongs in Ting: name the files it has not indexed, send the uncut lists, and
    resolve in-repository Python modules. Land's NOTE to Ting through creator carries that request.
  - *One line per file.* Calls go per file, so a line per file shows which file reached or which answer was
    unreadable. One total line would hide the file that turned the carry down.
- **Option not taken.**
  - *(b) Read a bare count, or in-repository unresolved names, as no reach for Python until Ting is fixed.* That
    turns a known blind spot into a pass, for a saving of seconds per join.

## Amendment 2 (2026-12-25): the set stays open through its partnered landing

- **Who decided:** the designer, on Orc-Dan's decision needed set-kept-through-squash (fc28ee17, #55868), from
  creator #55865, taking Orc's option (b).
- **What changed (SPEC v5.5 §17 step 8).** Requests still release at their close, and their folders go. The set
  itself no longer ends at the last member's close: it ends when every squash carrying one of its requests has
  landed at G6, together in one batch. Closing or removing a member's folder never ends it. The orchestrator ends a
  set early only to abandon its work. The landing reads the set's still-open record, and the end after the landing
  retires it to `<set>.retired.json`.
- **Why.** At Jin on 12-25, store-version-set was ended after its joins and before its final squash, and the partner
  evidence the squash needed went with it. Creator reopened it and ordered sets kept through the partnered squashes
  and their landing, whatever happens to the folders. An operational rule alone (option a) would not do it: the
  automatic end at the last close comes before any squash, so it would cause the same loss with no orchestrator
  involved.
- **What it keeps from creator #53107.** No request, folder or partner merge is retained through integration. Only
  the set's record stays, and it ends at the landing, before the integration run. The cost is the one step 2 already
  accepts: the next set in the same zones waits for this set's end, now the landing rather than the last close.
- **Option not taken.** (a), operational only: orchestrators run no `set --end` before the landing, and the automatic
  end stays at the last close. It leaves the automatic path losing the same evidence.
