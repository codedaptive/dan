# 0168: the Director and the designer share a tab, and the orchestrator's tab is `Orc-<team>`

- **Status:** superseded by ADR 0172: Bob's 12-22 tab groups (creator #42261) replace these tabs. It was built as
  `seat-tabs` (Orc-Dan #36272).
- **Date:** 2026-12-18
- **Who decided:** Bob decided it on 2026-12-18 at 12:2x, through creator #36271, as part of the Director change for
  every team. He asked for Dan 2.x's text, "so 1.x and 2.x match". The text is SPEC-dan-2x-herdr-core §12.1 (ADR 2006,
  Designer-Dan2x).

## What changed in the spec
- **New: SPEC v5.5 §27 step 6, "Seat tabs".**
  - Tab `direct` holds the Director and the designer.
  - Tab `Orc-<team>` replaces `orc` and holds the orchestrator and the lander.
  - The `staff` tab and each lane's tab stay as they are.
  - One rule, `tab_of`, gives every seat's tab. It is changed in place.
  - The change applies at a team's next `codeteam2 up` or loop restart.
- **§27 step 5.** The last bullet now covers the per-team launchd wakes creator set up while the change was built
  (creator #36214), not only the pilot's. Creator removes each one once its team runs on a Dan with the timed wake.
- **§27 step 7.** This step was step 6, "Done when", and now also covers the tabs.

## Why
- **Bob asked for the 2.x text.** So the table and the one-rule bullet are 2.x §12.1's, in 1.x's words. Nothing in
  them is 2.x-only:
  - 2.x's `herdr.tab` label;
  - its step numbers;
  - its "Step 6 shows the tabs" line.

  Those stay out, because 1.x has only the herdr panes.
- **The lander is `[seats] lander`,** the key §24 step 3 names for the integrator's seat. On 2.x it is the same seat.
- **Running panes:** Bob said existing sessions move without a restart "if herdr allows". The spec says the same, and
  says that a pane herdr cannot move goes to its tab at the session's next start.
