# 2046: the idle clean skips a folder that is not its own work tree

- **Status:** accepted.
- **Date:** 2026-12-25
- **Who decided:** land chose it in ff-unique-work-top (a76248c43), and Orc #9392 brought it to the designer, who folds
  it into the spec.

## What changed in the spec

- **SPEC-build-output-clean §4 item 6, new.** A request folder that is not its own work tree top gets no make run. The
  idle clean skips it, prints one line naming it, and records nothing.

## Why

- A make run in a folder that is not its own work tree top would run the enclosing tree's Makefile, and could clean
  another folder's files. SPEC v5.5 §28 step 1 already refuses that run at a landing or a retirement.
- §28 step 1's refusal record goes in the request's record because that clean ends the request and removes its folder.
  §28 item 7 leaves the idle clean of open folders to SPEC-build-output-clean §4, which was silent here. An idle folder
  stays open and is skipped again on the next pass, so a record would only repeat itself.

## Options not taken

- **Record the refusal as §28 step 1 does.** That would write a record on every hourly pass for a folder that is still
  in use, and no reader acts on it.
