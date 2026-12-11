# 0023: The coordinator applies hand-back doc wording in a request folder

- **Date:** 2026-11-30
- **Who decided:** Designer-CodeteamJJ, on Orc-Codeteam-jj's request (#21712), taking Coord-runtime's wording
  (#21710).
- **What changed in the spec:** SPEC-branch-flow-v5.5 §4 step 6 said the coordinator applies every hand-back's doc
  wording in one pass before the squash, but not where. It now says: in a request folder of its own (`wo-cut`,
  commit there, join), never in the zone folder.
- **Why:** the squash takes only the commits under the zone's bookmark (§7 step 1: `jj squash --from
  '<origin>..<zone>'`). An edit made in the zone folder sits in its working copy, above the bookmark, so the squash
  would leave it behind. A request folder's join moves the bookmark onto the edit, as it does for every request.
- **What it replaces:** nothing. The step was silent on the folder.
