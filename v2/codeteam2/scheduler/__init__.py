"""The runtime: a team's sessions in herdr, and the loop that runs them.

One herdr workspace per team: a `staff` tab (the orchestrator, assistants, and the codeteam2
daemon) and one tab per lane. Each session lives in a pane labelled with its herdr agent name.

The loop (`codeteam2 run`) reads every session's real state from herdr each tick and acts on
facts instead of guesses:
- messages are delivered (herdr `agent prompt`) only when their recipient is idle or done (or herdr
  shows it working while its own turn has ended: between_turns), never into a blocked agent (herdr
  refuses that itself as well). Everything waiting for a session goes in one prompt, so a burst of messages costs one wake, not one each (Bob, 2026-10-25: sessions
  were woken too often). A message waits up to gather_s for others to join it;
  runtime commands (/compact, the resume line, /exit) always go alone;
- a lane with mail that is not running is started, up to the lane cap; at the cap, a lane that
  has been idle longer than swap_idle_min with nothing waiting is sent /exit to make room, except a
  lane the user put on hold (team/held/<key>), one whose pane shows a subagent's view or whose input
  box holds unsent text, or one whose /exit was cancelled or withheld for its background work in the last BG_HOLD_S
  (it keeps its slot; the next idle lane goes instead). A lane that has waited STARVE_ALERT_MIN while a lane holding
  a slot keeps its exit cancelled or withheld for background work is named to the orchestrator once per wait;
- an agent blocked longer than blocked_alert_min is reported to the orchestrator (and Bob gets a
  herdr notification), once per episode;
- nothing is typed into a session whose input box holds unsent text (someone is typing), or whose
  pane shows a subagent's view instead of its main conversation (what is typed would reach that
  agent); its mail waits, and Bob is told if that lasts draft_alert_min with real mail queued. When the
  session is idle or done, or its own turn has ended (between_turns), delivery walks a viewed pane back to
  main through its agent list, one key a tick, while its input box holds no unsent text, and the mail
  follows once main shows. A walk that has sent WALK_KEY_CAP keys in one view episode sends no more and is
  raised once: a NOTE to the orchestrator, or a herdr notification to Bob when the session is the
  orchestrator;
- held mail (refused, or three prompts without a turn) waits for a change: it goes back to the queue
  when the session's herdr status changes, it completes a turn, or the loop starts. Three prompts without a
  turn also open the session's no-turn episode: the orchestrator gets one NOTE naming the messages newly held
  and Bob one notice, and nothing is prompted to that session until the episode ends (those changes, herdr's
  state_change_seq moving, or a [codeteam] prompt later in its transcript). When that prompt ends
  the episode, held messages its headers name are delivered; only the rest return to the queue. A delivered prompt is
  put back only while herdr shows the session idle or done: one herdr shows working is not typed into again, however
  long its turn runs, and its next turn starting counts the prompt taken;
- a session started for mail gets that mail in its first prompt;
- starts go one at a time: a planned start waits while another session's start, made less than START_STAGGER_S
  ago, has not shown its first turn (start_or_hold); up's and launch's starts wait the same way (up_start);
- once a start's first turn has shown, the agents its transcript listed are checked against its agent file's
  Agent(...) allow-list (check_agents): missing ones get a resume, up to three while request-lead is missing and one
  otherwise, held back while background work is running in the session; still missing after the last, or the resume
  cancelled, the orchestrator gets one NOTE (none when it is that session) and Bob one notice;
- ride-along messages (codeteam's own reports, such as patrol's) never start or wake anyone: they
  go with the next prompt that delivers real mail;
- a session idle idle_exit_h (default 1) with nothing waiting is ended, except the ones the user talks to, a
  session the user put on hold, and one whose pane shows a subagent's view or whose input box holds unsent text; a
  lane ended this way gets `make zone-clean` in its zone folder once it has exited (clean_idle_lane.py);
- with `[v2] idle_mode = "clear"` (default "compact": refresh_idle's compaction at 150k, and refresh_at_point's at the hook's 70% point), a session
  idle refresh_idle_min (50), or idle at all once its context reaches the hook's 70% point (prepare_point.py), with
  nothing waiting, no background work and at least CLEAR_MIN_TOKENS (50k) of context is asked for /refocus and
  `/start-clean seat/<product>/<key>/handoff` when moot answers for it; once its handoff reads back from moot, a staff
  seat gets /clear and `/seat-resume <key>` and a lane an idle /exit, its next start beginning with `/seat-resume <key>`.
  When moot does not answer, or the handoff does not read back, it is compacted instead, logged only; when a
  command the clear types has no file the session can see, staff gets the refresh instead (queued only when its own commands have files) and a lane is left to the
  idle exit, logged once (runtime_idle_clear.py);
- no stop (idle, swap, sleep, down, halt, restart-when-safe) sends /exit or Esc to a session unless herdr's pid and
  birth token for its pane equal the identity the tick recorded for its start, checked before the /exit
  (capture_identity.py, identity_refused.py; a session started before identities were recorded is adopted by the
  tick when its process was born within START_GRACE_S of its start record, else its stop is refused); a dialog answer follows only such a checked stop (confirm_exit answers only a pending stop whose record holds an
  identity; any other dialog is left for a person), and halt's Enter is checked again itself; otherwise its record gets `unknown owner: <pid>`, logged, and the session is left running
  (`down --close` then keeps the workspace). A refused stop is tried again after STOP_RETRY_S, doubling per refusal up to
  STOP_RETRY_MAX_S, and the idle, swap, sleep and agents stops make no herdr call until then. A seat refused for
  UNKNOWN_OWNER_RECOVER_S (10 min) has its pane's process read once (recover_unknown_owner.py): a `claude` command line with
  the seat's session id (current or earlier) or `--name <display>` is adopted as its identity and the episode ends;
  otherwise the orchestrator gets one NOTE (none when the seat is the orchestrator) and creator one record, and the
  seat is left alone. `codeteam2 status` shows
  `unknown owner: <pid>` for such a seat, not its herdr state. Mail is checked the same way, before any key: no text and no key go
  into a pane that fails it, and its messages are held with `unknown owner: <pid>` as the note (runtime_deliver.py).
  A permission prompt's No and its Enter take the same check: a refused No sends no key and no mail and is checked
  again after another 2 min (runtime_permission_no.py). The one exception is mail to a session with a start record
  from before identities were recorded and not adopted: it is never stopped, but its mail is typed with a log line
  each time until its next start, or its adoption by recover_unknown_owner (typing_refused.py; SPEC-gortex-additions-2026-11-28, section 3, point 7);
- a session marked by `codeteam2 restart-when-safe` is ended once it is idle with no queued mail and no
  background work, and starts fresh on its next message (restart_marked.py);
- v1's patrol checks run every patrol_min; with `[v2] status_lists` on, the task lists' exception lines ride
  along once, when first seen, to the orchestrator and a changed milestone summary to each designer, waking no one;
- a session held in Claude Code's API retry wait (runtime_api_retry.py) gets an Esc, after the identity check, once the retry
  line has stood 5 minutes and a seat of the same model family has finished a turn since the wait began (the
  machine-wide record, model_turns_path.py), and the resume line once a read shows the line gone and herdr no longer shows the session working; a turn whose
  pane and transcript both end on an API error is reported once and gets one resume line after the same proof (runtime_api_stall.py); helper agents hung on
  an API request are named in one NOTE to their session, and helpers whose records show them dead in one NOTE of
  their own (runtime_hung_helpers.py); a dead lead's patrol line follows the lead's own records (lead_state.py).
`plan()` holds the scheduling rules as a pure function, so they are tested without herdr.

Each public function lives in its own file of this package; each public method of Runtime is in its own
runtime_<method>.py file. A private helper may share the file of the function that uses it. Constants live in constants.py or in the file of the code that uses them. The ones in the
import lines below are re-exported here; the rest are imported from their own file. Runtime is imported first: the function imports below then bind ts, plan, bundle, real, last_mids and
the transcript readers to the functions, over the same-named submodules.
"""
from .runtime import Runtime
from .runtime_refresh_idle import REFRESH_COMMANDS
from .runtime_run import REACT_MAX, REACT_S
from .runtime_confirm_exit import BG_HOLD_S
from .runtime_tick import PANE_CLOSE_DELAY_S
from .constants import (BUNDLE_MAX, COMPACT_GRACE_S, GATHER_S, LEAD_TAB, PASTED_OPEN, READY, READY_STABLE_S, STAFF_TAB,
                        START_GRACE_S, STOP_GRACE_S, TURN_GRACE_S, WARM_S)
from .ts import ts
from .record_state import LOCAL_COMMAND, _record_state
from .tail_lines import _tail_lines
from .transcript_state import transcript_state
from .last_enqueue import last_enqueue
from .last_typed import last_typed
from .last_turn_end import last_turn_end
from .transcript_usage import transcript_usage
from .prompt_header import prompt_header
from .prompt_names import prompt_names
from .real import real
from .bundle import bundle
from .last_mids import last_mids
from .plan import plan

__all__ = ["BG_HOLD_S", "BUNDLE_MAX", "COMPACT_GRACE_S", "GATHER_S", "LEAD_TAB", "LOCAL_COMMAND", "PANE_CLOSE_DELAY_S",
           "PASTED_OPEN", "REACT_MAX", "REACT_S", "READY", "READY_STABLE_S", "REFRESH_COMMANDS", "Runtime", "STAFF_TAB",
           "START_GRACE_S", "STOP_GRACE_S", "TURN_GRACE_S", "WARM_S", "_record_state", "_tail_lines", "bundle",
           "last_enqueue", "last_mids", "last_turn_end", "last_typed", "plan", "prompt_header", "prompt_names", "real",
           "transcript_state", "transcript_usage", "ts"]
