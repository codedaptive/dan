# 0209: the move record after a publish says pending, then running, and failed only on a failure

- **Date:** 2026-12-23
- **Status:** accepted, not built (land's order publish-status-pending)
- **Who decided:** the designer, answering Orc-Dan #46867 (moot `decision needed dan publish-status-pending`). It
  takes land's pick (#46862), which Orc-Dan recommended.

## What changed in the spec

`zone/docs/SPEC.md`, the zone moves after a publish (`move_zones_onto`, `publish_landing`, `folderless_failures`):
- **Before the first move,** each zone about to move is recorded as `pending`. While its own move runs, it is
  `running`. Both keep the published mark where one applies. A moved zone leaves the record, as before.
- **`failed-after-publish` is written only after a move has failed.** When the moves raise, that applies to the zone
  whose move raised and to zones already failed. Zones not yet started stay `pending`.
- **The same safety on a crash.** A command that dies mid-moves leaves its zones `pending` or `running`.
  `retry_zone_moves` retries them as it retries a failure, and `folderless_failures` keeps them as it keeps a failure.
- **Old records.** A `failed-after-publish` written before this change still reads as a failure and is retried.

## Why

- **The old write was a crash guard, but it said the wrong thing.** Every zone was written as failed before any
  move ran, so that a command dying mid-moves left the zones to be retried. The guard worked. But any reader of the
  record during an ordinary publish saw a failure that had not happened. A status line, a patrol or a person then
  chased failures that were only moves waiting their turn.
- **`pending` and `running` keep the guard.** The retry pass already retries every listed zone with a folder or a
  branch. So a zone left `pending` or `running` by a dead command is retried exactly as before. Only the word
  changes, and it is now true.
- **Failure NOTEs are unchanged.** They were already sent only on a real failure.

## Options not taken

- **Keep `failed-after-publish` and teach every reader that it may mean "not yet moved".** That leaves one word with
  two meanings. Every new reader would have to learn the exception.

## Amendment 1 (2026-12-23): the raise path reads each locked zone against the base (Coord-land #47623, Kong)

When a `move_zones` call raises before it returns, the library does not say which of the zones it locked raised.
Land's first build wrote every such zone `failed-after-publish`. A zone the call had already moved then read as
failed, though it sits at the base, and it stayed listed as a failure until a retry cleared it. Now each of those
zones is read against the base. One already at the base is written `pending`, and the retry finds it moved and drops
it. The rest are `failed-after-publish`, as before. No zone that failed is shown as fine, and no moved zone is shown
as failed. Option not taken: keep the blanket failure. It is safe, but it is a false failure that someone may chase.
