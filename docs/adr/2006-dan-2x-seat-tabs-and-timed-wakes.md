# 2006: Dan 2.x groups seats into tabs by one rule, and wakes a seat on a timer

- **Status:** accepted.
- **Date:** 2026-12-18
- **Who decided:** Bob, 2026-12-18, through creator (dan-2x #320, Orc-Dan2x #321), queued for 2.x. Bob decided
  three things: the tab `direct` holds the Director and the designer; the orchestrator's tab becomes `Orc-<team>` and
  holds the orchestrator and Nagatha; and the Director gets a real timed wake (30 minutes in the pilot) and is left
  out of `team_idle`. The designer made the calls listed under Why.

## What changed in the spec
- New: §12 "Seat tabs and timed wakes" of `docs/design/SPEC-dan-2x-herdr-core.md`.
- §5: `herdr.tab` comes from the rule in §12.1.
- §6: §12's two items are ordered once step 1 has landed, beside step 2. Step 6 lays out the tabs of §12.1.
- §11.3: step 2's start sets `herdr.tab` from that rule.

## Why
- **One tab rule for herdr and hc.** On 2.x a tab is the `herdr.tab` label. The herdr panes already take their tab
  from `tab_of`. Changing that one function, and moving it to where both can reach it, gives both places the
  grouping with no copy. That is why nothing in `v2/codeteam2/herdr/` changes.
- **Seats are found by what the manifest already says.** The Director is the agent `director`, the designer is the
  role `designer`, and Nagatha is `[seats] lander`. No new key is needed for the tabs.
- **The loop sends the wake, not a launchd job per seat.** The loop already runs for every team and delivers its
  mail. A wake then needs no install or removal step, and it follows the normal rules: halted, held, delivered at a
  turn end.
- **A generic setting, `timed_wake_min`, with a generic text.** The Director's role says what its check is, so the
  text does not repeat it. Any other staff seat can use the same setting.
- **The seat's own channel, not general.** A line every 30 minutes would bury the general room.
- **Never more than one wake waiting, and the last one sent is kept in the seat's record.** A busy seat does not get
  a pile of checks, and a restarted loop does not send one early.
- **Every timed-wake seat is left out of `team_idle`.** Its timed turns are not the team's work. Counted, they would
  hide a stuck team, which is the case the line exists for.
- **Ordered beside step 2.** Neither item needs hc, and neither touches what step 4 rewrites (how state is read).
  Nothing is cut before step 1 lands, so M1 is untouched.
