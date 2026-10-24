Recover from a compaction. Read your handoff and re-orient before doing
any work.

The SessionStart hook normally injects this automatically after a
compact. Run this command when it did not fire, when you are resuming in
a fresh session rather than a compacted one, or when the injected text
was thin and you want the full picture.

STEP 1 — find the RIGHT handoff

Two things make this harder than it looks. After a compact your session id
is unchanged, so the direct lookup works. After a FRESH session it is a
new id and you cannot know the old one. And more than one agent may be
working from this same directory on different things, so a bare search
returns handoffs that are not yours.

Try the direct path first, and only if you are resuming a compact:

    moot_memory_get on session/<session_id>/handoff

Otherwise search, and expect several results:

    moot_memory_search("handoff <repo-name>")

For each candidate, read enough to establish three things before choosing:

- WHICH REPO it names. Discard anything not this one
- WHICH AGENT wrote it. A bilby handoff is not yours if you are skippy5
- HOW RECENT it is, and whether its branch still exists

If exactly one survives, say which one you took and why, then continue.

IF MORE THAN ONE SURVIVES, STOP AND ASK. List them: agent, timestamp,
branch, and the first line of each. Let the operator pick. Two agents run
from this directory on different work, and picking the wrong handoff means
confidently continuing somebody else's task.

Guessing here is worse than asking. A wrong handoff does not announce
itself: it reads as perfectly coherent context for work you were never
doing.

STEP 2 — walk back only if you need to

The handoff links derivesFrom the most recent checkpoint note, which
links back through checkpoint-70, -50 and -30 for that session. Use
moot_connection_search from the handoff to follow the chain.

Walk back only if the handoff leaves you short. That is the point of the
chain: one read on resume, deeper history on demand, rather than dumping
the whole session into a fresh context.

STEP 3 — check the ground truth

The handoff describes the world as it was when it was written. Before
acting on it, confirm what is actually true now:

    git -C <repo> log --oneline -5
    git -C <repo> status --porcelain

A handoff that says a branch was pushed and a repo that says otherwise
means the push failed after the note was written. Trust the repo.

STEP 4 — say where you are

In a few lines: what this session is picking up, what the handoff says is
in progress, anything the repo contradicts, and what you intend to do
first. Then wait.

Do not start work in this turn. Orientation is the whole job here.

IF THERE IS NO HANDOFF

Say so plainly rather than guessing. Read .claude/active-mission.md and
the recent git log, report what you can establish, and name what you
cannot. An honest cold start beats a confident wrong reconstruction.
