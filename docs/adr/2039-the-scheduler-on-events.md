# 2039: the scheduler on events

- **Status:** accepted. M4 builds it.
- **Date:** 2026-12-24
- **Who decided:** the designer, for step 4 of herdr-core §6, in the plan's order as step 3 was (creator #3005). It is
  written from the lanes' §7 confirmations (Orc #7323, #7327) and loop's seven questions.

## What changed in the spec

- **herdr-core §13, new.** The plan for step 4, the scheduler on events. §6 step 4 now ends "The plan is §13.
  **Done:** §13.9."
- **herdr-core §11.3 piece 3.** Step 4 replaces the transport's label search with the address recorded at the seat's
  start.

## What it settles, and why

- **A seat's state, turn ends and exit come from one event stream** for the team. At the loop's start and after a
  `missed` event, the state comes from `list`. herdr's counters, which a short turn could slip past, are no longer
  needed.
- **The loop's own starts and stops of a seat move in step 4, not step 5** (loop's question 5). The loop can learn a
  seat's state from hc only if the seat runs in hc. Step 5 keeps the whole team's start, stop, halt and restart, the
  loop's own terminal, the forced stop and the exit dialogs.
- **The recorded address is the seat** (loop's question 7, runtime's birth token). Sending only to the address `run`
  gave cannot reach another program, so the pid-and-birth identity checks retire. hc's docs do not promise that an
  address is never given out twice, so a contract row proves it on a real hc, across removal and a restart of the
  suite's own core. If the row fails, the checks stay. A terminal with a seat's labels at another address is reported,
  never sent to or stopped.
- **hc's draft wait is accepted** (loop's question 1). §3 already chose `terminal.send` for delivery. It waits at most
  60 seconds after a person's last key, which is shorter than 1.x's wait, and in return the draft reader and the
  typing hold retire.
- **`started: true` proves the Enter landed** (loop's question 2), so the own-paste repair retires. `started: false`
  uses the existing no-turn path.
- **What no event carries stays until it is seen** (loop's questions 3 and 4). The subagent-view and task-list readers,
  and the retry-line reader, stay. They read through `Terminals.read` until a one-time observation shows that `send`
  reaches the main conversation, or that a retry wait shows in a status message. Deleting them on a guess could send
  mail into a subagent's view.
- **`show_in_herdr` retires** (loop's question 6). Once seats run in hc, no herdr pane shows them. What the Herdr app
  shows is step 6's.
- **The run record carries the Director's item D** (Director-Dan2x #6296). Each run records its address, the run
  before it, the reason, and an empty parent that step 8 fills for a helper. Each delivery records its attempt. A
  later count then needs no migration.

## Options not taken

- **Keep a Dan draft check beside `send`.** That would keep a screen reader that §7 retires, to cover a person who
  pauses for more than a minute halfway through a line.
- **Find the seat by its labels on each delivery.** Two live terminals can carry one seat's labels, and then the
  first match is a guess.
- **Move the seat starts and stops in step 5.** Until then the scheduler would read events from seats that do not
  run in hc.

## Amendment 1 (2026-12-25): a seat in error, and a start for a due wake

- **Who decided:** the designer, answering loop's B-3 review as Orc #8672 brought it.
- **What changed in the spec:** herdr-core §13.4 gains "A seat in `error` takes mail": `error` stays its own state and
  is never mapped to `idle`, and the delivery rule takes mail for it as for `idle`. herdr-core §12.2's "Never more than
  one waiting" adds that a due wake is one REQUEST, so a start that carries it in the first prompt files no second one
  in the same tick.
- **Why:** §13.1 lists `error` as a state, and §13.5's API-error watcher and `status` need to see it; mapping it to
  `idle` to get mail delivered hides it from them. A turn that ended on an error leaves the program at its input box,
  so the mail is safe to deliver. §12.2 already says one REQUEST every `timed_wake_min` minutes; a second row in the
  start's tick breaks that, and the text now says so where the start is.

## Amendment 2 (2026-12-25): agent_view in plain text, and a stream that ends

- **Who decided:** the designer, answering loop #8885 as Orc #8891 brought it; the stream line is the docs seat's
  coverage gap, Orc #8874.
- **What changed in the spec:** herdr-core §13.4 gains a sub-bullet under "A subagent's view and the task list":
  `agent_view` decides from the agent list below the input box alone, and its placeholder check retires. herdr-core
  §13.1 gains "A stream that ends": `take` returns no events, the stream reads `ended`, and the loop opens a new one
  and counts the gap as `missed`.
- **Why:** §13.4 already retires a reader that needs faint text. The placeholder check told the empty box's faint
  `Message @x…` from a person's draft of the same words only by intensity, so in plain text a draft looked like a view.
  That held the seat's mail, and the walk back would press keys into the person's draft. The agent list sits outside
  the input box, so no typed line can make it.
- **The risk taken:** a subagent's view with no agent list on screen now reads as the main conversation, and mail can
  reach that view. §13.6's observation, which decides whether the view readers stay at all, settles it.
- **The adapter's own error kinds** (Orc #8910, Kong's finding on shared's continue-ports-terminals-2): herdr-core §6
  step 1's landed port names `core_unreachable` and `bad_reply`, kept as two kinds. An unreachable core is an outage
  that a restart of the core ends, and §13.7 already records recovery after a core restart as a reason to start a
  seat. A reply that is not JSON is a fault that a wait does not end. One kind would make every caller guess which.
- **Option not taken:** keep the plain-text placeholder check until §13.6's observation. It holds mail and presses
  keys on a person's typing until then, which is the error the draft reader's retirement was meant to end.

## Amendment 3 (2026-12-25): a slash command and started false

- **Who decided:** the designer, answering loop's m4-delivery-holds-2 as Orc #9278 brought it.
- **What changed in the spec:** herdr-core §13.4 "The Enter" gains "A slash command is delivered when `send` returns":
  a `send` of text that begins with `/` has delivered it whether it answers `started` true or false, and it never goes
  through `redeliver`. A `send` that fails is a failure as for any message.
- **Why:** a slash command is run by the program and need not start a turn; §2 saw `/exit` answer `started: false` and
  take effect. Sent through the no-turn path, a working `/clear` or `/compact` would be typed up to three times and
  then held, repeating its effect each time. Mail must start a turn, so the no-turn path stays for mail.
- **Options not taken:** a live hc check of each command's answer before 2.x goes live. Whatever it shows, the command
  is delivered, so the check would change no code. Holding the command after three tries holds a command that worked.

## Amendment 4 (2026-12-25): one timed wake per tick on every step, and when an interrupt has taken

- **Who decided:** the designer, answering loop's hc-error-start-wake as Orc #9333 brought it.
- **What changed in the spec:** herdr-core §12.2's "one REQUEST" for a due wake now covers every step of the tick, the
  plan step included: whichever step files it first sets the seat's time, and no later step files another.
  SPEC-api-retry §2.3 confirms an interrupt only when the line is gone and the state is `idle` or `error`; `blocked`
  or no state does not confirm it.
- **Why:** §12.2 promises one timed wake every `timed_wake_min` minutes, and the start's case was only the one loop
  had met first. "No longer working" was written for herdr's two states. Under hc it would also count `blocked`, and
  the resume line typed into a permission question answers the question. `idle` and `error` are the states §13.4
  already takes mail at, so the text narrows to the code.

## Amendment 5 (2026-12-25): no send to a herdr pane, and the compaction grace

- **Who decided:** the designer, answering loop's m4-delivery-holds-2 rework as Orc #9444 brought it.
- **What changed in the spec:** herdr-core §13.4's herdr-pane bullet no longer says "in the loop's delivery": the draft
  hold it keeps is the tools' (`codeteam-type-all`, `codeteam-continue`). A new bullet says the 2.x loop never sends
  to a herdr pane; a seat with no live run record gets no mail from it. Under the slash-command bullet, a `/compact`
  delivery starts the compaction grace whether `send` answered `started` true or false.
- **Why:** teams move from the TUI to hc whole at the switch (§8), so the 2.x loop never runs a team whose seats are in
  herdr panes. A sending herdr path would need the identity checks §13.3 retires, which reopens Kong's severity 1 on
  that work. Amendment 3 made a slash command delivered when `send` returns. With `started: false` no turn end comes,
  so without the grace the next mail would be typed into a compacting session.
- **The agents check's moment** (loop's ff-plan-one-timed-row, Orc #9508). SPEC-agent-check §1.1 said "once the
  session is ready", herdr's word. Under hc it reads "at its input": state `idle`, `done` or `error`, the states
  §13.4 delivers at, as loop's check now does.

## Amendment 6 (2026-12-25): a seat's deliveries, bounded by run

- **Who decided:** the designer, answering loop's m4-delivery-record as Orc #9655 brought it.
- **What changed in the spec:** herdr-core §13.7's "Each delivery" gains two sub-bullets. The record keeps only the
  live run's delivery entries. When a run ends, its entries leave the record and its run row keeps the messages
  delivered and the redeliveries as counts. A start by another process in the same tick may lose one entry, and that
  is accepted.
- **Why:** with no bound, a seat's record grew one entry per message for as long as the seat lived, and the loop reads
  it every tick. Loop proposed keeping entries since the seat's last turn start, the horizon `last_mids` uses. That
  would also drop the history the Director's telemetry item D keeps the record for ("a later count needs no
  migration"). Bounding by run keeps the live record small and leaves a count on every run's row. The race costs one
  count at most, never a message.
- **Option not taken:** since the last turn start. It keeps the record smaller, but a later count over runs would have
  nothing to read.
- **Correction (Orc #9756, loop's m4-delivery-record build).** Amendment 6 said each run's row keeps the counts, but a
  seat keeps one run record and the next start replaces it. The counts now ride on the run-end event the loop already
  writes when it sets `ended_at` (address, `ended_at`, exit code, the two counts). That event is the history item D
  counts from. No run log of its own is added, since the events already are one.
  The designer's first correction named a run-end event the loop "already writes"; it writes none (loop #9765, Orc
  #9766: `record_end` alone, at the state watcher and at a start). The history is one run-end line through the loop's
  log (`Runtime.log`) at both places, naming the seat, address, `ended_at`, exit code and the two counts. A run-end
  event file was not taken, since it would be a new store.
