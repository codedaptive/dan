# 2067: When teams switch from 1.x, and the Herdr view as step 6

Date: 2026-12-28. Decided by: Bob, question `replacement-order`, option A (creator #15724, Orc #15728); recorded by
the designer.

## What changed

herdr-core §6 states the switch criteria. Teams switch from Dan 1.x to 2.x once team lifecycle and recovery are
done (step 5 and §15.10's decided items), Bob's Herdr workspace and tabs are done (step 6), a 30-minute operational
trial has passed, and the candidate has been qualified and published (step 10). Remote machines (step 7), helpers in
other harnesses (step 8) and the deletion of the remaining herdr and tmux code (step 9) move to after the switch.

herdr-core §16 plans step 6: an app port in shared to name spaces and tabs, the loop naming the team's space and tabs
at `up`, `restart` and seat start, `down --close` removing finished terminals, and one observation in the app with a
scratch team. §16.7 defines the trial, including the handoff-continuity and no-1.x-file checks Bob asked for.

## Why

Bob's priority is replacing 1.x operationally (creator #15041). What a team needs on its first day is lifecycle,
recovery, a view Bob can use, and a release that can be named. Machines, other harnesses and the code cleanup can
follow without holding anyone back. The trial proves the pieces together before any team depends on them.

## Amendment 1 (2026-12-28, Orc #15811, decision down-close-loop)

`down --close` removes every finished terminal of the team, the loop's included, and names a live loop as still
running. `down` does not end the loop, so the space can keep the loop's terminal. Ending the loop on `down` was the
other option, and was left out because it is a separate scheduler change for no gain to the view.

## Amendment 2 (2026-12-28, Orc #15978)

The `herdr.tab` label is `<team>.<tab>` rather than the bare tab name, so two teams on one machine never share a tab
when `name_tab` names it. The step 6 observation also brings up a second scratch team to check this.

## Amendment 3 (2026-12-28, set herdr-view, Orc #16568)

The loop reaches the Herdr app through a required `SchedulerPorts.herdr_app`. The program wires `HerdrAppCommand` and
tests use `FakeHerdrApp`. The loop names the view once per `up`, and each tab gets its bare `tab_of` key as its name.

## Amendment 4 (2026-12-28, decisions herdr-app-contract-real and herdr-app-available, Orc #17788, #17803)

Loop's run of the app contract against the real app (21 rows: 13 pass, 5 fail, 3 not run; record in `v2/RESULTS.md`) showed where §16.1 was silent.
§16.1 now says: `available()` means installed and does not ask the window; a rename that raises means "not
confirmed", since a hung window can take the name when it resumes; the suite checks error types, not message text;
rows the real app cannot produce run against the fake only; the suite takes ids from its caller for the one real-app
run. §16.2 now retries any `HerdrAppError` on ticks within the same 60 seconds, not only an unknown id, so a window
opened after `up` still gets its names. Why: making `available()` probe the window would block the loop up to the
app's timeout and, cached, still miss a window opened later; the tick retry covers that case with no new call.
Decided by Designer-Dan2x on Orc's recommendations.
