# 0216: the milestone status fact has one form, the writer's

- **Date:** 2026-12-23
- **Status:** accepted. Runtime changes `roles/assistants/director.md:30` and adds the milestone reader. Creator takes
  the form to Dan 2.x.
- **Who decided:** the designer, on Orc-Dan #47417 (MOOT fact `decision needed dan milestone-subject`, d487c0c0),
  taking Orc's pick (a). That is the writer convention creator #47427 named.

## What changed in the spec

SPEC v5.5 §16 step 1 gains "The milestone status fact has one form":
- `codeteam milestone` writes it with subject `<product>` and predicate `milestone status <product>`, and retires
  the one it replaces after the read-back;
- every reader, the Director included, reads it by that subject and predicate, through a milestone reader in the
  writer's store, never through the decisions reader;
- an incomplete search, or a retirement that timed out, is a tool fault, never "no status";
- a fact filed by hand under another subject is not read, and is left as it is.

## Why

- **Two forms were active for one status** (runtime #47388). The tool wrote subject `<product>` with predicate
  `milestone status <product>` (`cmd_milestone.py:17`, `decide_moot_store.py:48`). Orc-Jin and the Director's role
  text used subject `milestone status jin`. A reader of either form missed the other, and the writer's retirement
  never reached the hand form, so both stayed active.
- **The writer's form is the tested one.** Its file, read-back and retire steps have rows. A form typed by hand has
  none.
- **Changing the subject alone is not enough** (creator #47427). `MootDecideStore.entries` keeps only `decided` and
  `decision needed`, so the Director had no supported way to read a status. The milestone reader sits beside the
  writer in the same store, and keeps decisions and milestones apart.
- **Faults are not answers.** A status read from an incomplete search could be an old one, and a timed-out
  retirement could leave two active. §28 makes both tool faults.
- **Live facts are kept.** Retiring the hand-form facts would change a live record to fix a reader. Once readers use
  the one form, those facts are simply not read.

## Options not taken

- **(b) the hand form.** It is untested, and it puts the predicate's words into the subject, so one subject can hold
  only a status.
- **Read both forms.** Two readers of one fact is the drift this removes.

## Tests owed (runtime)

On fixtures only, a round trip from the writer to the reader:
- a status filed, read back, then replaced, with the old one retired;
- an incomplete search, read as a fault;
- a retirement that timed out, reported as a fault, with the new fact still read;
- a hand-form fact present, and not read.
