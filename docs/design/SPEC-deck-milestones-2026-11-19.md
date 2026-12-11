# Deck: the milestone lists (addendum to SPEC-deck-2026-11-02)

Designer-CodeteamJJ, 2026-11-19, for the status-lists objective (~/dev_docs/forge-design/15-OBJECTIVE-status-lists.md,
Bob 2026-11-18). SPEC-deck-2026-11-02.md and SPEC-deck-look-2026-11-04.md stay where Bob's specs live
(team-codeteam/design/Designer-Codeteam/specs/). This file adds only what the objective needs. Where
SPEC-deck-look's "Not in this version" (:151) section, which reads "New data, new keys, mouse input, animation
(Flightdeck's moving connectors), a web view." (:153), and this file differ, this file wins for the
milestone lists: the objective is newer (Orc-Codeteam-jj, 2026-11-19, #6379). The same holds for SPEC-deck-look's
left-column row (:48), which ends "then one `halted` box": the column goes on after it with the milestones panel.

## Source
As built by status-lists-deck (v2, agent-aaa84766396526868 with agent-a35712dd2aaf04268, tip aabcc590, queued
2026-11-19); the files named below are in that change.
- A team's milestone list is the Claude Code task list `<product>-milestones`
  (`v2/codeteam2/milestones_list_id.py`), the list its designers keep when the manifest has
  `[v2] status_lists = true`. The orchestrator keeps its own list, `<product>-orc`, which the deck does not read.
- The deck reads it from disk: one JSON file per task in `~/.claude/tasks/<list id>/<n>.json`
  (`read_task_list.py`). It reads `id`, `subject` and `status` (`pending`, `in_progress`, `completed`; anything else
  shows as `?`) and nothing else. A file it cannot read, or that is not a JSON object, is skipped. The deck never
  writes or locks the folder.
- It re-reads the list every 5 s, as it does messages.db.

## Snapshot key
- A team row carries `milestones`: a list of `{"id", "subject", "status"}`, ASCII-digit ids of up to 18 digits ascending as numbers,
  then the rest by id as text (`read_task_list.py:32`).
- The key is absent when `status_lists` is off, or the list is missing or empty. With it absent, the snapshot and the
  render are unchanged.
- A team the deck reads as v1 (no `v2/launch` folder under the team home, `<worktree_root>/team`; `collect.py:1609`) carries no `milestones`: the
  list is kept by v2 sessions, so a v1 team has no block in the panel (Coord-v2's deck-interface-doc gaps, item 1).

## Where it shows
- The objective says: "the deck shows each team's milestone list as one panel, read from the list files", and its
  Done line says "The deck shows every team's milestone list" (15-OBJECTIVE-status-lists.md, How it works item 6;
  Done).
- So the lists show in one milestones panel. It has a block for each team whose row carries a list: `status_lists` on
  and at least one task (Snapshot key above), read from the list files whether the team is up, down or halted. With
  no team's list to show, there is no panel.
- The panel is the `milestones` box in the deck's left column, after the team boxes and the halted box (`render.py`
  `_left`; `web/js/deck.js`). A halted team, and a team that is down with no sessions, have no team box (`_left`), so
  the team boxes carry no milestone rows: the panel alone shows the lists. Each block starts with the team's name
  and `<done>/<total> done`, done counting the tasks `completed` (`milestones_panel_rows.py`, `milestonesPanel.js`;
  built by milestones-panel, 2026-11-20, replacing the first build's rows in the team box).
- Each line shows the task's subject and its state.
