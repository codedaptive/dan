"""Reading a Claude Code session's screen from its plain text: does the pane show a subagent's view instead
of the session's main conversation, does it show Claude's "Background work is running" question after an
/exit or its "Do you want to proceed?" permission question, and is it waiting out an API retry (the status line above its input box).

The input box is the line that starts with ❯ between two horizontal rules. The permission question draws no
input box: its ❯ marks the selected choice row, not an input line.

A session that has started agents can show one of them instead of its own conversation (Claude Code's
agent view): its agent list is drawn below the input box, one row per agent, the shown one marked ⏺
and the others ◯ (`main` is the session itself), and the empty box's placeholder reads
`Message @<agent>…`. Anything typed then goes to that agent, not to the session (Coord-model-benchmarks,
2026-10-29: three deliveries typed into its request lead's view started no turn of its own). So on delivery
codeteam walks the pane back to `main` through the agent list, one key a tick (view_key), and types the
mail once main's conversation shows.

bin/codeteam-continue reads plain and PROMPT off this package (through dan.runtime.continue_tool);
bin/codeteam-type-all reads exit_dialog and agent_view.
"""

KIND = "logic"
