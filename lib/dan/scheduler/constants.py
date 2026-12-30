"""Constants several scheduler files read, and the grace periods plan reads (kept here so plan.py stays one pass)."""


TURN_GRACE_S = 50            # after a delivery, wait this long for the turn to show before the next.
                             # Claude Code writes a prompt to the transcript only after its UserPromptSubmit
                             # hooks finish, and they may take their whole 30 s timeout (2026-11-06: codegraph
                             # prompt-hook under load; 25 s here put back prompts that were running)
COMPACT_GRACE_S = 600        # the same wait after a delivered /compact: Claude Code writes the command to the
                             # transcript only when the compaction ends (34 to 40 s on 2026-11-12, longer for a
                             # big context), and a second /compact compacts the summary again
STOP_GRACE_S = 90
STOP_WAIT_S = 180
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
HEARTBEAT_FLOOR_S = 60
HERDR_NAME_DEADLINE_S = 60

COMPACT_COMMAND = ("/compact Keep the Refocus report and the handoff above verbatim as the working state. "
                   "Summarize everything before them in a few lines.")
RESUME_LINE = ("Compaction done. This turn is recovery only, before any queued work. Use only your current team's "
               "authorized records for your own seat, in this order. 1. Read the product mission in the charter. "
               "2. Run handoff --read for your own team and seat, with the exact codeteam2 binary and team manifest "
               "your role supplies; never read a handoff file yourself. 3. With a MOOT backend, retrieve your own "
               "seat's recent journal and relevant work history and decisions. 4. Only if the handoff is missing, "
               "unreadable or written before your last completed turn started, or recall fails, use the newest prior "
               "local transcript you are authorized to read that an earlier launch record binds to this same team and "
               "seat, never one found by searching session ids or folders, and name that source; without one, continue "
               "from the records you have. 5. Reconcile the mission and open work against newer authorized "
               "instructions, the specification, your checkout and current records, and say what was superseded. Keep "
               "every hold, freeze and pending question. Never repeat a send, filing, answer or landing. 6. Name the "
               "next unfinished action and end this turn; apply newer mail before you resume work. These steps are "
               "also in team/claude/skills/seat-resume/SKILL.md in your team folder when that file exists.")
REFRESH_COMMANDS = ("/refocus", "/prepare-for-compact", COMPACT_COMMAND, "/recover-from-compact")
