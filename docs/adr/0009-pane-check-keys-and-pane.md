# 0009: Which keys the pane check guards, and in which pane

- **Date:** 2026-11-29
- **Who decided:** Designer-CodeteamJJ, clarifying SPEC-gortex-additions item 3 (Bob via Bob-chat-session #20378) on
  Coord-loop's question (#20977).
- **What changed in the spec:** SPEC-gortex-additions item 3, "Typing into a session's pane".
  - The check guards the keys typed to stop, compact or resume a session: `/exit` now, `/compact` and resume later,
    the keys the paragraph already named. Mail typed into a session is not among them.
  - The text says "the pane it types into" instead of "the named tmux pane": the loop's sessions run in herdr agent
    panes, and runtime's in tmux windows.
- **Why:** Coord-loop asked whether mail falls under the check, and pointed out that the loop's panes are not tmux
  panes.
