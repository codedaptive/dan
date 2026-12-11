"""Reading a Claude Code session's screen (herdr `agent read --format ansi`): is someone typing in
its input box, does the pane show a subagent's view instead of the session's main conversation, does
it show Claude's "Background work is running" question after an /exit or its "Do you want to proceed?"
permission question, does it show an API error line, is it waiting out an API retry (the status line above its input box), and does its
input box show vim's `-- INSERT --`.

The input box is the line that starts with ❯ between two horizontal rules. The permission question draws no
input box: its ❯ marks the selected choice row, so permission_prompt is read before draft. Claude Code shows a
suggested next prompt there in faint text (SGR 2) when the box is empty, so only text drawn at
normal intensity counts as a draft: something a person typed and has not sent. Seen on the smoke
team, 2026-10-25: `❯\\xa0\\x1b[2mSmoke task 4\\x1b[0m` is a suggestion, not a draft.

A session that has started agents can show one of them instead of its own conversation (Claude Code's
agent view): its agent list is drawn below the input box, one row per agent, the shown one marked ⏺
and the others ◯ (`main` is the session itself), and the empty box's faint placeholder reads
`Message @<agent>…`. Anything typed then goes to that agent, not to the session (Coord-model-benchmarks,
2026-10-29: three deliveries typed into its request lead's view started no turn of its own). So on delivery
codeteam walks the pane back to `main` through the agent list, one key a tick (view_key) while its input box
holds no unsent text, and types the mail once main's conversation shows.

bin/codeteam-continue reads plain, draft and PROMPT off this package (through bin/land_v55/session/continue_tool);
bin/codeteam-type-all reads exit_dialog, agent_view and draft.
"""
from .constants import OTHER_ESC, PROMPT, SGR, TASK_ROW_SELECTED  # noqa: F401
from .plain import plain  # noqa: F401
from .typed_text import typed_text  # noqa: F401
from .task_list_focused import task_list_focused  # noqa: F401
from .draft import draft  # noqa: F401
from ._agent_rows import AGENT_ROW  # noqa: F401
from .agent_view import VIEW_PLACEHOLDER, agent_view  # noqa: F401
from .view_key import view_key  # noqa: F401
from .api_error import API_ERROR, api_error  # noqa: F401
from .retry_line import retry_line  # noqa: F401
from .insert_mode import insert_mode  # noqa: F401
from .exit_dialog import exit_dialog  # noqa: F401
from .permission_prompt import permission_prompt  # noqa: F401
