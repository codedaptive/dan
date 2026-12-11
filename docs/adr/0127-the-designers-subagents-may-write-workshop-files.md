# 0127: The designer's subagents may write workshop files

- **Date:** 2026-12-11
- **Who decided:** Coord-hooks' pick (#30866), from building workshop-files-guard. The designer wrote the line, as a
  gap §23 left open.
- **What changed in the spec:** SPEC v5.5 §23 step 2, "Who writes them", now reads "its own session ... and the
  subagents it starts". The guard tells them apart as it already does: the same `CODETEAM_SESSION`, and no
  `CODETEAM_SWT`.
- **Why:** the charter refuses workshop files to the floor ("what it does" 4). A subagent the designer starts works
  on the designer's brief, and the designer commits and joins its work, so it is part of the workshop.
- **The designer's call:** this differs from §11, where the integrator's subagents are refused `land` and
  `publish`. §11 limits who runs a step that moves the shared branches. §23 limits whether the floor changes the
  spec and the rules. A designer's subagent is not the floor.
