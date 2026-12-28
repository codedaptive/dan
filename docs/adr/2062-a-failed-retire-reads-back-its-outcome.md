# 2062: A failed retire reads back its outcome

Date: 2026-12-27. Decided by: the designer, on shared's port of 1.x 1c82774aa1 (port-retire-outcome) under Bob's
replacement priority (creator #15041), with Kong and shared recommending it (Orc #15207).

## What changed

herdr-core §10.2 adds one exception to "a verb fails when the store does not answer". A retire that fails after the
new fact is filed reads the timeline back and reports `settled` (exit 0), `still active` (exit 1) or `unknown`
(exit 1). The new fact stays filed in every case.

## Why

Before this change, the verb raised after filing the new fact, so nobody could tell whether the old one was still
live. The read-back says which. Both doubtful outcomes exit non-zero, so a caller never takes "the old fact may
still be live" for success.
