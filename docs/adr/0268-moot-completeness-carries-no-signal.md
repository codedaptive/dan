# 0268: MOOT's completeness label carries no signal; a full page is the only incomplete search

- **Status:** accepted. Runtime's moot-readback-followup (fc6f856e1) already reads this way.
- **Date:** 2026-12-25
- **Who decided:** the designer, on Orc-Dan's decision needed moot-completeness-signal (#54797), taking the pick of
  runtime, Kong and Orc, from creator #54741.

## What changed in the spec

1. **SPEC v5.5 §16 step 1, the milestone status fact.** A new bullet says what makes a MOOT read incomplete:
   - Dan never reads `meta.completeness`. A reply is read by its data.
   - A search is incomplete when it returns a full page, as many facts as the reader's limit (100). That stays a tool
     fault (§28), never "no status".
   - A read has failed when it has no reply (a transport failure or JSON that does not parse), when its `meta` or
     `data` is null, or when its data holds no facts list.
2. **The retire read-back.** "Settled" now needs a read that has not failed, in place of "a complete read", and
   "Unknown" drops "is incomplete".

## Why

- **The label is the same on every reply.** MOOT puts `completeness: incomplete` on every envelope, writes included
  (creator #54741; the designer's own MOOT calls today show it on every search, get and file). Read as a fault, it
  made every decide, milestone and retire against live MOOT fail, which was runtime's sev 1 on 129b1d942.
- **A full page is the one truncation Dan can see.** A search that returns exactly its limit may have more facts
  behind it, so "no status" or "not retired" cannot be read from it. A shorter page holds every match.
- **The spec states what Dan does.** "Incomplete" had no meaning Dan could check. This names the checks the reader
  makes, so the writer and every reader agree.

## Options not taken

- **Keep reading the label and ask MOOT to fix it.** Every live read would stay a fault until MOOT ships, and the
  label is MOOT's to define, not Dan's.
- **No page check at all.** A truncated search would read as "no status" or "not retired", which is the error §16
  guards against.
