# 0294: the clean gate judges a listed folder by its state

- **Status:** accepted; hooks is building it (#65704).
- **Date:** 2026-12-29
- **Who decided:** Bob's lifecycle fix, approved via creator (#65697, #65698). The designer accepted hooks' reading (#65738) for the spec.

## What changed in the spec (SPEC v5.5 §29 step 3)

The dirty-folders gate used to refuse every listed folder, for every lane. That blocked lead starts across the whole team (Orc-Dan #65685, #65709). Each listed folder is now judged by its state:
- **joined, waiting on zone tests or a verified push:** active work, refusing nothing, even in its own lane;
- **a failed landing:** refuses nothing and is escalated at once;
- **published residue:** refuses only its owning lane's steps, and that lane is notified at once.

Every listed folder stays in the report. The handling of an unreadable record does not change.
