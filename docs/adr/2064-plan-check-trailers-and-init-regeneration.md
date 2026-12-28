# 2064: Plan-check selects request-trailered commits; init's docs seat and launch scripts

Date: 2026-12-28. Decided by: runtime squash mtqxsxnr (built), carried as fix-forward mtqxsxnr#7 by Orc-Dan2x #15321;
recorded by the designer.

## What changed

SPEC v5.5 records three behaviours the runtime already has:
- plan-check judges only commits whose `Wuji-Request` trailer names the request, and refuses a history that has
  commits but none with it;
- `init` adds no docs seat, silently, when the manifest is unreadable or `seats` is not a table;
- `init` rewrites managed launch scripts atomically and warns, skipping that seat, on a model refusal.

## Why

The docs seat found the spec silent on what landed. The spec follows the code here; nothing new is decided.
