# 0104: A zone holding only receipts is drained

Date: 2026-12-08

## What changed in the spec

SPEC v5.5 §11 step 2: a zone that descends from the base, and whose net diff from it touches only check receipts
under `validation/jin/` or `.jin/`, is not open for the drain.

## Why

Every drained ccjin team's zones carried receipt-only commits past the base, so the drain check never reached
nothing-open. Creator's hotfix 356d57ac (`drain_items.py:63-68`) counts such a zone as quiet. A receipt records a run;
it is no work to carry across the move, and dropping it from the drain weakens no check (G1-G9 are unchanged). Kong
found the code without a spec line (sev 1 boundary), and `.jin/` was named in no spec; both prefixes are named now.

## Who decided

Designer-CodeteamJJ, on Coord-land #27311.
