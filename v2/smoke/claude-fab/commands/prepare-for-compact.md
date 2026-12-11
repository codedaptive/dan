Write the post-compact handoff and file it to moot. Do this now, in this
turn, before anything else.

You are writing for a colleague picking this work up cold. They can read
moot and they can read the code. They cannot read this conversation, and
everything that lives only here is about to be gone.

Give them context, not commands. No "you must", no "always", no "never",
no checklist to obey. They get their own judgment once they are oriented;
your job is to orient them.

Cover, in your own words and your own order:

- What we are building and why
- Where things stand: done, in progress, untouched. Name the in-progress
  thing precisely, by branch, task id, or half-edited file
- Decisions and the thinking behind them, especially the ones that would
  look arbitrary from outside
- What failed and how it failed. The failure mode matters more than the
  fix
- Exact strings that matter: errors, config keys, response shapes, commit
  SHAs, file:line anchors. Quote them verbatim
- What is still open, including what nobody decided
- Where you would pick up if you were the one continuing, and why

Skip anything they would get from just reading the code. Do not summarise
the conversation turn by turn. If the operator overruled you or you
changed your mind, say so and say why: that reasoning is often the most
useful thing in the document.

THE ACTIVE PLAN

If you are holding a plan — an approved multi-mission plan, a decomposition
you and the operator agreed, anything the next session would otherwise have
to reconstruct — record it as part of this handoff.

File the plan itself, not a reference to it. Write it out:

- The plan as approved, in full. Every mission or step it contains
- Which parts are done, which are in flight, which are untouched
- The dependency order, and which seams the ordering came from
- Anything the operator ruled on mid-plan that changed it

File it with moot_file_memory to:

    plans/<project>/<plan-slug>

and link it to the handoff with moot_link_memories, kind derivesFrom, so
whoever reads the handoff finds the plan from it.

Then say, in the handoff itself, that the plan is filed and where. Tell
them to re-read it if it is not already in their context.

WHY IT HAS TO BE THE WHOLE PLAN

Assume the reader has no access to your `.claude/` directory. It is
gitignored, so `active-mission.md` and anything else you left there does
not travel — not to another machine, not to a fresh clone, not to a
teammate. A handoff that says "see the plan file" is a dead reference to
them.

They may well need to write their own plan file from what you give them.
Give them enough to do that: the plan as text, not a path to it.

IDENTIFY IT SO IT CAN BE FOUND

More than one agent may be working from this directory on different
things, and a later session searching for its handoff will see all of
them. Nothing about a handoff is self-identifying unless you make it so.

Open the body with these four lines, before anything else:

    repo:    <repository name>
    agent:   <your agent name>
    branch:  <the branch this work is on, or none>
    written: <ISO timestamp>

Then the handoff proper.

A reader discards on repo, then on agent, then takes the most recent. Give
them all three or they cannot.

FILING

File it with moot_file_memory to:

    session/<session_id>/handoff

Put the session id in the body as plain text too, so the note stays
findable by search if a link breaks.

If checkpoint notes exist for this session at session/<session_id>/
checkpoint-30, -50, or -70, link the handoff to the most recent one with
moot_link_memories, kind derivesFrom. If a link fails, say so and carry
on: a filed note with a broken tunnel is recoverable, an unfiled note is
not.

If moot is unreachable or the write fails, print the entire handoff in
chat so it can be pasted somewhere safe. Say plainly that it did not file.
A handoff believed filed and not filed is the worst outcome available.

WHEN YOU ARE DONE

Confirm in one line: filed or not filed, and where. Then say:

    Ready. Run /compact now.

Do not do anything else in this turn.
