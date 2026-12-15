"""Constants several scheduler files read, and the grace periods plan reads (kept here so plan.py stays one pass)."""


TURN_GRACE_S = 50            # after a delivery, wait this long for the turn to show before the next.
                             # Claude Code writes a prompt to the transcript only after its UserPromptSubmit
                             # hooks finish, and they may take their whole 30 s timeout (2026-11-06: codegraph
                             # prompt-hook under load; 25 s here put back prompts that were running)
COMPACT_GRACE_S = 600        # the same wait after a delivered /compact: Claude Code writes the command to the
                             # transcript only when the compaction ends (34 to 40 s on 2026-11-12, longer for a
                             # big context), and a second /compact compacts the summary again
STOP_GRACE_S = 90           # after /exit, the lane counts as leaving for this long
STOP_RETRY_S = 30            # a stop the identity check refused waits this long before its next try, doubling
STOP_RETRY_MAX_S = 600       # per refusal up to this cap. The wait grows because a refused stop retried every 2 s
                             # poll ran 8,233 times in 11 h on 2026-12-10; the cap bounds it to 10 minutes
GATHER_S = 30                # a message waits this long for others to join its prompt (bounded)
WARM_S = 240                 # a session whose turn ended this recently is prompted at once: its prompt
                             # cache is still warm, so a wake is cheap and waiting only adds delay
BUNDLE_MAX = 10              # messages in one prompt at most
WALK_KEY_CAP = 8             # keys leave_view sends per view episode. With one footer pill showing the walk is
                             # down, down, enter (the esc after it is screen_hold's, not the walk's). Each
                             # further pill adds a down (modelled, not live-checked) and a keyboard left on a
                             # subagent's row adds an up (live-checked for one row up; deeper rows are modelled).
                             # 8 allows that and stops a walk that is going nowhere
READY_STABLE_S = 12          # ready and quiet this long, well after its start: a session's first turn has run
LEAD_TAB = "orc"             # the orchestrator and designers' tab
STAFF_TAB = "staff"          # the other standing sessions and the loop

COMPACT_COMMAND = ("/compact Keep the Refocus report and the handoff above verbatim as the working state. "
                   "Summarize everything before them in a few lines.")
RESUME_LINE = ("Compaction done. Do steps 1-3 of .claude/commands/recover-from-compact.md (find your handoff, walk "
               "back if needed, check the repo), then carry on with the work in progress.")
REFRESH_COMMANDS = ("/refocus", "/prepare-for-compact", COMPACT_COMMAND, "/recover-from-compact")

# The end of moot_file_memory's tool name whatever its MCP prefix (mcp__plugin_mootx01_memory__moot_file_memory).
FILE_MEMORY = "__moot_file_memory"
