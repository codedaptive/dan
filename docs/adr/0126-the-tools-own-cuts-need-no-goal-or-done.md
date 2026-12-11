# 0126: The landing tool's own cuts need no goal or done

- **Date:** 2026-12-11
- **Who decided:** land chose it in its commit (cut-goal-done 4215c8bf: "a --staff-as-orc harness cut is exempt").
  Kong's check raised it through runtime (#30840) and Orc-Dan (#30842). The designer wrote the line.
- **What changed in the spec:** SPEC v5.5 §4 step 1 ("The cut writes the task down") gains one sentence. A cut the
  landing tool makes for its own steps (`--staff-as-orc`: the docs pass's stamp, `commit_stamp.py`; the migration's
  move, `cmd_migrate.py`) needs neither `--goal` nor `--done`. A seat's cut, the designer's or a staff seat's
  included, gives both like any other.
- **Why:** the goal and done exist so that the lead is briefed from the record (charter, "what it does" 2). The
  tool's own cuts start no lead and have no task a person or a seat wrote. Requiring them would make the tool invent
  text.
- **The designer's call:** the exemption is for the tool's cuts only. No role text tells a seat to pass
  `--staff-as-orc`. A seat that cuts, the designer included, writes its goal and done.
