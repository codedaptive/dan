# cli lane

CLI: bin/codeteam (v1: init, tiers, unit, squash, push-up, accept, promote, the sweeps and patrol), the role templates in roles/, its shell tests and the docs.
The lane owns bin/codeteam, roles, tests, docs, README.md and MANUAL-zones.md. Its path is "." (the whole repo), as the zone lane's is; the other lanes own folders.

## Push-up walls (R-3)

`codeteam push-up` checks every path the push changes before it writes anything, and passes the team's manifest to lane_walls for `orchestrator_owns`. The paths run from the merge base of the lane branch and the target (exchange; base for a lab team) to the commit pushed. A rename counts by both names, and a deletion counts. Each path goes through `refused_by` in share/claude-hooks/lane_walls.py, the same rule zone-guard.py uses. See docs/RULINGS.md (R-3) and zone/docs/INTERFACE.md.

- Paths compare exactly as git records them. `V2/x` is not inside `v2`.
- A case-only match of another lane's area is refused.
- The cli lane has path "." and other lanes own folders, so lane_walls treats it as walled (the zone lane is walled the same way). It may change any path outside the other lanes' areas, not only its owns list. The other areas are v2, zone's owns (zone/, share/, the zone bin/ tools) and the four model lane folders (model/research, model/benchmarks, model/cost-analysis, model/reporting). A change there is refused, and so is a reference doc in docs/reference, docs/internal/reference or docs/_public/reference named for another lane (by its zone name, or by a stem in zone/zone-docs.json): it is that lane's, or the orchestrator's when no lane has the zone (S-7). A path the manifest's `orchestrator_owns` lists is refused for every lane, the cli lane included, naming the orchestrator (S-8).
- One refused path stops the whole push. Nothing moves. The refusal lists each path with its owner: a lane, or the orchestrator.
- There is no override flag. `--untested` does not skip the check.
- The remedy is one NOTE to the orchestrator that names the files (global rule 3). The owning lane or the orchestrator makes the change.
