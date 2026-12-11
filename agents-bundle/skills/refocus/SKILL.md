---
name: refocus
description: Shrink the working context to what matters before a compaction. Writes a four-part report (learned true, learned false, completed, pending) as the whole message; in a codeteam session the loop types the next command (the handoff, then the compaction). Use before every compaction (codeteam prompts at 70% of the compaction window), or when the operator says refocus.
---

# Refocus

A long session holds its beginning and its end well. The middle is what
compaction summarizes away. This skill puts the state of the work at the
end, so the compacted session reasons from a short, clean report.

The purpose is focus. A smaller active context supports sounder judgment.

## First, the task list

Bring your task list up to date first (TaskList, TaskUpdate, TaskCreate): mark done what is done, add what is open
and missing, and delete every stale entry: done, no longer wanted, a duplicate, or covered by another. Touch only
your own list. One line per task, each subject starting with its milestone tag
(`[M16]`) or `[found]`. The report then holds only what the list cannot: the
state of the work in hand.

## Write the report

Make the report your whole message. One fact per bullet. Anchor each fact
to its evidence where one exists: a commit SHA, a file:line, a command
result. Include only what the next decision depends on.

### Learned — true

Facts established this session that the work depends on. Where a fact
replaced an earlier belief, state the fact as it stands now.

### Learned — false

Beliefs held earlier this session that proved wrong. For each, state the
wrong belief and the fact that replaced it. This list keeps a later turn
from re-deriving the same mistake.

### Completed

Work finished and verified, with where it landed.

### Pending

The work still owed is on your task list. Here, only the task in hand: its next step and anything it waits on.

### Then stop (codeteam sessions)

In a codeteam session, write the report as your whole message and end your turn. The loop types each next command
itself, one per turn (the handoff command, then the compaction, then the resume), and keeps the report verbatim.
Do not run the handoff command yourself.

In a session the owner drives himself, close the report by asking him to check it; when he corrects something, write the whole report again with the correction in place; when he confirms it, give him this line to run:

```
/compact Keep the Refocus report above verbatim as the working state. Summarize everything before it in a few lines.
```

## After the compact

Start from the report. Treat the two Learned lists as known, Completed as
done, and Pending as the work queue.

Before acting on a fact that names a file, a commit, or a running process,
check it again. Those change while the session runs.
