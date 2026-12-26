# 0278: the deck leaves an unknown ~user path as written

- **Status:** accepted, describing code already built (`lib/dan/deck/expand_user.py:7`).
- **Date:** 2026-12-26
- **Who decided:** the designer, on Orc-Dan #56148 (docs fix-forward tsryzxpr#6, sev 3).

## What changed in the spec

lib/dan/deck/SPEC.md, `collect`'s path paragraph and the `queue_conf` and log lines (text already folded by the docs seat, docs-job-74,
a2c97a129; this ADR records why): a `~user` path whose user is unknown stays as written. The deck
uses it literally, as a relative path, through collection and in any error line, and the refresh carries on.

## Why

The code already does this (it calls the files port's `expanduser`, which returns such a path unchanged), and no
spec line said so. One bad path in a manifest or variable should not stop the whole deck's refresh. Its folder then
reads as missing, which the deck already shows.
