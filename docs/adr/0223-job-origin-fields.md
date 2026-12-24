# 0223: a build-queue job names its origin in three fields

- **Date:** 2026-12-23
- **Status:** accepted. Buildq writes the fields at admission, and land's review sweep supplies `review-sweep`.
- **Who decided:** the designer, on Orc-Dan #47852 (MOOT `decision needed dan sweep-attribution`), from creator
  #47818 and Director-Dan's note: 20 Tao submissions carried no session, and overlapped by 28 seconds.

## What changed in the spec

`zone/docs/build-queue.md` gains "Origin". Every job file carries `source` (`manual`, or the automatic producer's
stable name), `zone` and `session`. They are written at admission, and `null` where the submitter does not know
them. They are attribution only, and grant nothing. A file without them reads as all three `null`.

## Why

- **Three fields (option A), not one string (option B).** The job file already keeps its facts as separate plain
  fields: `team`, `worktree`, `lane` and `lane_reason`. One origin string would need a format, and a parser in
  every reader. Two runners read these files, so the two parsers could drift. A `null` field says plainly that a
  value is unknown, where a string would need a placeholder.
- **Attribution, never authority.** These values come from the submitter, so they cannot be verified. Admission
  stays the verified ticket and team admission of the slot contract (ADR 0206). So an automatic check cannot take
  a turn by naming itself, and creator's "no bypass" holds.
- **Optional for readers.** Dan 2.x shares the job files. A missing field read as `null` keeps both runners reading
  every file, as the `always` field did (ADR 0206 amendment 1). Creator takes the fields to Dan2x for adoption.

## Options not taken

- **One `origin` string** (option B), for the reasons above.
- **Inferring zone and session from the worktree path.** A sweep runs in its own folder for many zones, so the
  path names the wrong one.

## Amendment 1 (2026-12-23): the keys, and a source nobody names (Coord-buildq #47948)

Buildq's job-source-record (261b5b030) met two gaps, and both of its picks are taken.

- **A source nobody names is `null`.** A timer, or a producer that does not name itself, had no allowed value,
  because the section allowed only `manual` or a producer's name. `manual` now needs `CCDAN_SESSION`, and with no
  session and no producer name `source` is `null`, as `zone` and `session` are when unknown. Calling a timer
  `manual` would be the guess this ADR refused.
- **The keys.** A producer sets `CCDAN_JOB_SOURCE` and `CCDAN_JOB_ZONE`. The session is `CCDAN_SESSION`. All three
  are read through `env_name` under SPEC v5.5 §30. `CCDAN_ZONE` already exists, but it holds the lane folder's
  path, not a zone name. Reusing it would mean parsing a path into a zone, which the options-not-taken list above
  refuses. The values stay attribution only, since anything can set them.
