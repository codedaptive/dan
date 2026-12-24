# 0230: A zone is in one open set at a time, and the next set waits for its predecessor's end

- **Status:** accepted. Built already: `_check_zones` in `lib/dan/landing/folders/set_command.py` refuses it, and the
  `set` usage line says "each in no other set; exit 2". No code changes.
- **Date:** 2026-12-24
- **Who decided:** the designer, answering creator #48965 (from Jin #48959: four sets share zones, and the later ones
  cannot be named). Creator: "Preserve one active set per zone now." It agrees with Orc-Dan's assessment, #48970.

## What changed in the spec

SPEC v5.5 §17 step 1 gains two bullets:
- **One open set per zone.** A zone is a member of at most one open set. Naming a set with a zone that another open
  set holds is refused, exit 2, naming that set.
- **The next set waits for its predecessor's end.** The tool keeps no queue of sets. The orchestrator keeps the order
  of its next sets and names each one once the set holding its zones ends (step 8). Nothing proven before then
  carries over to it.

## Why

- **The text never said it.** The refusal has been in the tool since the first sets build (c6cd25188). The spec did
  not mention it, so Jin met it as a block rather than as a rule it could plan around.
- **A zone's set answers three questions.** Which partners the zone has (`membership.py`: "A zone is in one set at a
  time"), which merge its G4 runs on (step 4), and which set its squash lands with (step 5). A zone in two open sets
  would have two answers to each, so the refusal is part of the design and not a gap in the tool.
- **Fresh validation already happens.** A set named after its predecessor ends starts on the published base: the
  publish moves every zone (§9), a member's join runs G1 on the merge with its partners' sides (step 3), and G4 runs
  again whenever a partner zone's tree changes (step 4). A member zone's work outside the set lands alone in the
  meantime (step 5, §19).
- **No queue.** A recorded queue that names a set automatically when its predecessor ends would be new machinery for
  ordinary sequencing, which the orchestrator already owns. Four sets do not need it (Orc-Dan #48970). If a team
  regularly keeps more sets waiting than its orchestrator can track, that case is a next-review item, not a change
  made now.
