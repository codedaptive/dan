# 0111. A zone Wuji refused is tried again only after a change

Date: 2026-12-09

Decided by: creator #28711, marked REQUIRED (moot: every after-publish zone move refused, Orc-Wuji #28704), ordered by
Orc-Codeteam-jj #28719 as land's moves-refused-backoff, with shared's new `refused` status (Orc-Codeteam-jj #28744,
#28745 and #28845). Written into the spec by Designer-CodeteamJJ on Coord-land #29007. Land's pick is taken.

## What changed in the spec

- §9 "The moves record": a zone that is not moved is tried again at each pass, except a zone Wuji refused.
- §9 step 3, under the ccwuji move, gains "A zone Wuji refused".
  - What counts as refused: an `after-publish` exit 3 for a zone that is neither a held lock nor a replay that
    conflicts. Such a zone stays in the moves record as `refused`, with Wuji's text.
  - When it is tried again: only once one of these has changed since the refusal:
    - the positions the moves record keeps for it, which a new publish moves;
    - its squash's change ID;
    - that squash's commit.
  - When the refused zone is the published one, no `after-publish` call naming it is made until then.
  - `later`, `conflicted` and `failed` keep the retry at each pass.

## Why

At moot on 12-09, `after-publish` refused every zone whose newest squash on origin was a jj-era one with no `Wuji-`
trailers, and the move service asked again every 18 s (moot #56366-#56379). Asked again with nothing changed, Wuji
gives the same answer.

Creator's requirement was to retry "only after the next publish or a state change". A new publish moves the
positions, and a zone's new work or a new squash changes its change ID or commit. So land's three-part key covers both.

A held lock clears when its holder lets go, with no change to the zone, so `later` has to keep the retry at each
pass. `conflicted` and `failed` keep it as the spec already had it; the order asked only for the refusal's backoff.

## Not chosen

- **A timed backoff.** A wait of any length still asks Wuji a question whose answer cannot have changed, and it
  delays the move after a change that would let it through.

Note, 2026-12-09 (Kong #29030, filed on orc oowrluzs): the bullet now says that while a refused published zone
is backed off, the zones its call would have moved wait with it, keeping their moves-record value, or `later` when
they have none. Wuji's refusal of a call names the published zone and marks every zone in the call, so they would get
the same answer. Land built it that way (move_zones_onto.py `_wait`); the first text left it unsaid.

Note, 2026-12-09 (Coord-land #29109, Orc-Codeteam-jj #29100): §9 step 3 now says that a zone with no zone folder is
in the after-publish call too. Its branch moves, no folder is made, and a refusal is backed off on its positions alone,
since it has no squash out. "One call moves every zone" already meant it, but land's move named only zones with a
folder, and zone/deck sat a day behind main. Wuji moves every named zone's branch and only the folders that exist
(Wuji SPEC-cli 06), so no new Wuji verb is needed.

Note, 2026-12-09 (creator #28171, from moot #28091 and aimodel #26996; Orc-Codeteam-jj #29136; Coord-land #29258):
§9 "The moves record" gains "One NOTE per change". The move tells the orchestrator about a zone only when its moves-record
value changes: put off, failed, refused, or moved after waiting. It never sends one per retry pass. A conflicted move
sends the orchestrator nothing, since its coordinator already gets one REQUEST per set of conflicted commits. This
widens to every status the note-once that moves-refused-backoff gave refused moves.

Note, 2026-12-10 (creator #29586, from Orc-Moot #29585; Orc-Codeteam-jj #29588): "One NOTE per change" becomes
"One NOTE per run of moves". The changes one run of moves finds, a publish's or a pass's, go to the orchestrator in
one NOTE, grouped by outcome with the number and names of each outcome's zones, and a run with no change sends
nothing. At moot on 12-10 one pass put 40 zones off as busy and sent 40 NOTEs, one per zone, which reached Orc-Moot as
four prompts needing no action. The order behind the bullet had asked for one NOTE per publish (creator #28171,
Orc-Codeteam-jj #29136), and rule 7 asks for one message per event; the first text said one NOTE per zone, and land
built it so. Which changes are told is unchanged: the three-passes NOTE becomes one group of the run's NOTE, and a
conflicted move still goes to its coordinator alone. Not chosen: telling nothing of a busy zone (Orc-Moot's other
option). A zone put off is a change of its value that the order listed, so dropping it would change what the
orchestrator is told, not only how often.

Note, 2026-12-10 (Orc-Codeteam-jj #29549, Coord-land #29611, Kong): §9 "The moves record" gains "A zone already on
the base". A zone whose branch and folder already have the new origin as an ancestor, with no squash out, and not the
published zone, a published zone not yet moved, or held, is in no call and gets no moves-record value; one the record
listed leaves it as moved. "Each zone the publish will move" never meant a zone with nothing to move, but the text did
not say so, and land's move listed every zone that was not published. While the published zone waited on a held
folder, the zones already moved with it were listed again at each pass: 52 NOTEs at codeteam-jj on 12-10. A zone with
a squash out still goes to the call, as before.

Note, 2026-12-10 (Coord-land #29615, from land's move-note-per-run): three readings of "One NOTE per run of moves",
each as land built it. `failed: <error>` is named among the outcomes, as the prose already counted a failed move. In a
batch, each member's publish is a run; the first moves every zone the batch's calls name, so a later one finds a change
only when a value changed since, and in practice a batch sends one NOTE. Making the batch one run would change the
publish's order of moves to save a NOTE that rarely comes. "A conflicted move" means a zone left `conflicted` in place,
which its coordinator alone is told of; a zone that moved with conflicts after waiting in the record is reported as
moved, since its value changed, and its coordinator is told its conflicts as before.

Note, 2026-12-10 (creator #29868, Coord-land #29888): "A zone already on the base" now covers a zone with a squash
out when that squash also has the new origin as an ancestor; a squash not yet on it keeps its zone in the call. The
first text kept every zone with a squash out in the call, so at aimodel on 12-10 orc, data and Model-Finder, whose
squashes had already moved, were reported busy and moved three or four times in ten minutes. A squash already on the
new origin has nothing to move, and its approval was kept or dropped when it moved (§7 step 4), so the call adds
nothing. Not chosen: leaving the line as it was and quieting the NOTE instead. The calls themselves were the waste.
