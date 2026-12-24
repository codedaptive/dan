# 0171: the 12-22 folds: by-hand tool-check, refused steps, publish refusals, hotfix routes and sets

- **Status:** accepted. The by-hand tool-check is temporary, until the tools are finished. Land builds it now; the
  publish refusals, the hand-hotfix published row and the set releases are built or ordered. ADR 0176 narrows
  "an end releases every partner merge" to the requests the set names.
- **Date:** 2026-12-22
- **Who decided:** Bob for the by-hand tool-check (19:1x, via creator: "for the time it takes to finish these
  tools"; Orc-Dan #42593) and for the Backporter stability rule behind the publish refusals (branch standard,
  2026-12-22). The designer made the other calls, answering the floor (Designer-Dan #41397, #41407, #41937, #42036,
  #42052, #42218, #42315, #42385, #42448, #42630).

## What changed in the spec

SPEC v5.5:
- **§5 step 1 and §28 step 2, a tool-check run by hand.** When tool-check fails on a named tool fault, the request's
  coordinator may record a passing direct `cctao check` with
  `codeteam-land <manifest> tool-check --by-hand <cctao json> --fault <text>`. The row is labelled `by hand`, names
  the fault and keeps the hand run's output; the join accepts it. A failing direct run is a failing build and is never
  recorded. A call without the fault or the output is refused, exit 3. The bullet goes when the tools are finished.
- **§28 step 2, a refused step is a tool fault.** A `REFUSED` record is never a pass and never a red: it names no
  failed test, sends nothing back, files no finding against a zone and starts no bisect. It writes one fault line,
  its NOTE goes to the refusal's owner, and at landing only its own batch is held.
- **§12 step 2, the publish refusals.** `codeteam publish` refuses while a security finding of any severity, a
  severity-1 finding of any kind, or a validation failure is open on a change in `main..candidate`, and when a
  published change's work orders cannot be read. This is the code as built (land's `publish_refusals`, 14349d93e).
- **§17 step 2.** `wo-cut --with` outside a named set is refused, naming both ways on.
- **§17 step 3, a partner's side.** A joined member's side is the zone commit that holds its join, not anything newer
  on its zone. A dropped tip that the zone does not contain is never a side.
- **§17 step 8.**
  - The sentence "Naming a set records each member zone's last squash" goes: since ADR 0159 the end reads only the
    named, published `Request:` rows, so that record has no reader (Coord-land #41873; Kong's sev 1 closes on it).
  - A member whose named orders have all published is released from its partners' requests and leaves the partner
    list.
  - `set --end` releases every partner merge, with no keep flag, and prints one line per merge it removed.
- **§22 step 4, the hotfix.**
  - A hotfix publishes through the hotfix verb (`ccwuji publish-hotfix` under `hotfix-tested`), or by hand
    (creator: `ccwuji publish-hotfix`, `zone-moves`, `accept-positions`). No Wuji port call publishes one; the dead
    Python `publish_hotfix` was removed (Kong #42599).
  - A hand hotfix gets its published row from `accept-positions`: the change ID (the `Wuji-Change-Id`, or the commit
    sha), the commit, the files, and the zone that owns them (`orc` for several zones or none).

## Why

- **A tool fault never stops work (house rule 3), and missing evidence is never a pass.** The by-hand tool-check row
  gives the join evidence when cctao's report breaks. A refused step is a fault to route to its owner, not a red to
  send back to a zone that did nothing wrong. Holding every batch behind one refusal would be a false stop.
- **Main is stable.** Bob's Backporter rule makes `main` take nothing less stable than itself, so the publish refuses
  open sev 1s and validation failures as well as security findings. The spec now says what the code already does.
- **One way in, one record.** Sets are the only source of partner merges, so the end can release all of them, and
  the G1 and G4 trees agree. A hotfix has two named routes and leaves the same published row either way, so the docs
  seat, bisect and findings see it.

## Left open

- §22 step 1 names creator and the orchestrator as the hotfix verb's callers. A 12-17 relay (Orc-Dan, creator
  #35678) adds Nagatha. Its source is unchecked, so the line is unchanged here.
- Land's command list has no `hotfix` verb today, only `zone-moves`. Until it is built, a hotfix goes by hand.
- Moving `main` to a new line is the one exception to the stability refusals. It is written with Bob's branch
  standard (lines, the line switch, `[branches]`), in the next ADR.
