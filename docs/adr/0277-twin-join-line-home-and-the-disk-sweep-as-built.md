# 0277: the twin join line goes to the job log, and the build queue's disk sweep as built

- **Status:** accepted, describing code already built (buildq mlwkrqzm, published c947c5139).
- **Date:** 2026-12-25
- **Who decided:** the designer, on Coord-buildq #56024 (Kong's FIX-FORWARD at
  `tests/buildq/runner/integration/test_slot_same_build.py:149-151`), taking buildq's pick, and on Orc-Dan #56026,
  folding buildq's hand-back wording for SPEC v5.5 §29.

## What changed in the spec

1. **zone/docs/build-queue.md, "A joined call gets the first call's output."** The join's own line,
   `ccdan slot: the same NAME is queued in this tree`, goes to the joined job's log, never to the caller's stdout or
   stderr. `served.py:33` already writes it there.
2. **SPEC v5.5 §29 step 1, new bullet: the build queue's disk sweep.** At the watchdog's disk floor it removes an idle
   tree's build-output folders, each picked through `dan.paths.is_build_output`, never one holding a git-tracked file.
   A tree whose `.git` entry exists but whose checkout git cannot read keeps every build-output folder. Only a tree
   with no `.git` entry is treated as tracking nothing.

## Why

- **The join line.** The paragraph promises that a joined call's stdout and stderr are the job's, byte for byte. A
  line of the call's own on either stream would break that promise for every tool, and a caller that parses the
  tool's output would read a line the tool never wrote. The job log is where the queue already records what happened
  to a job, so the line is found where an operator looks for it.
- **The disk sweep.** §29 step 1 already keeps one list of build output and one predicate, so the gate never waits on
  a folder the clean keeps. The sweep reads the same two, so it can never remove what the clean would keep.
- **An unreadable `.git`.** Kong found a sweep that read an unreadable checkout as tracking nothing, which could remove
  a tracked folder named like build output. Keeping the folders costs disk only, and a deleted tracked file cannot be
  taken back.
