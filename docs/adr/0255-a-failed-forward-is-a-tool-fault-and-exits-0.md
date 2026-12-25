# 0255: A failed cross-team forward is a tool fault, and `say` exits 0

- **Status:** accepted. This is the code as built (`cmd_say` returns no status). Loop closes FIX-FORWARD
  wwmmwusxqokzqrmzmztswtxxpzwwyuow#6 with no code change.
- **Date:** 2026-12-24
- **Who decided:** the designer, taking Coord-loop's pick (#51327, with Kong). It brings an older line into line with
  Bob's SPEC v5.5 §28 (2026-12-18, creator #36310, required).

## What changed in the spec

SPEC-mail-to-named-sessions-2026-12-02, "The record": a failed forward writes no link line. It is a tool fault: its
row stays queued for the retry, one fault line is written, and the command exits 0. The old text said it exits
non-zero.

## Why

- **§28 governs.** Bob: "Only a failing test or a failing build may stop work." A failed forward is neither, and §28
  says it governs any earlier line that makes a step a hard error. The mail spec's own line 54 already sends a failed
  or timed-out forward to §28 step 3's retry.
- **A non-zero exit would stop callers and double the fault.** `lib/dan/cli/forward.py:52` reads a non-zero child as
  failed and writes a second fault line, and runtime's `say.py:139-140` exits on it. The message is not lost: it
  stays queued and is retried.

## Options not taken

- **An exception to §28 and an exit code in `codeteam2` `main`.** It would make a queued, retried message read as a
  stop, which is exactly what §28 rules out.
