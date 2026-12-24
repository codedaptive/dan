# 0237: the 12-24 folds: info flags, idle seats, the mail hand-off, the forward deadline and the disk alarm

- **Date:** 2026-12-24
- **Status:** accepted. The spec now says what the code on develop-1.x (18d7281f0) does. The exceptions are the
  two code gaps under "Owed in code".
- **Who decided:** the designer, folding seven spec-only FIX-FORWARDs into the spec as built:
  - tptsnkur#121, from Orc-Dan #49856;
  - loop's yvvvxmuq#6, #9, #11, #17, #19, #30 and #31, from Coord-loop #49871 and #49875.

  The Director line is creator's #40190 ask.

## What changed in the spec

- **SPEC v5.5 §1, Jin off, "Where the flag must stand"** (#121).
  - An info flag on `prove`, `run` or `tests-for` counts only after the verb and before any `--`.
  - For `run`, it counts only as the first word after the verb.
  - The guard and slot admission follow this one rule, and a flag elsewhere leaves the call refused.
- **SPEC v5.5 §28 step 3** (#19).
  - The deadline table gains the mail forward: 15 s, logged as `forward-timeout`. The message stays queued and is
    retried.
  - A new bullet names the key `[v2] forward_timeout_s`, which is owed in code.
- **SPEC v5.5 §28 step 9, the loop's disk alarm** (#17).
  - Under 100 GB free, one `DISK LOW` alarm goes to creator and Bob only.
  - It fires once per crossing and re-arms after 2 h at 100 GB or more. An unreadable reading keeps the state.
  - It stops nothing. The old "Done when" step becomes step 10.
- **SPEC-v2-idle §1.2** (#30, #31).
  - A Director (agent `director`) is never ended for idleness.
  - The orchestrator, the designer and the Director make up the `keep_awake` set before the manifest's names are
    added.
- **SPEC-v2-idle §4.1** (#6). A call moved to the background is a background task too. It runs until any of:
  - a notification names its tool-use id or task id;
  - a stop of its task id succeeds;
  - its own result is an error.
- **SPEC-mail §1.3** (#9, #11).
  - A dangling manifest link to another machine's team is found by its target's file name, and queued only when the
    mail route names another machine.
  - There is no hand-off state: a queued forward reads `delivered` with the note `queued for <machine>`, and a failed
    or timed-out forward stays `queued`.

## Why

- **Each one is the code as built, and each is the right behaviour.**
  - **Info flags.** The position rule keeps a word that belongs to the command being run from counting as Jin's own
    flag. That is the guard's side of Bob's Jin-off rule (§1), so the safer, narrower reading is the one rule.
  - **The Director.** A Director that idles out stops its timed patrol (§27). Creator #40190 asked for this line.
  - **Background calls.** A call moved to the background is still running. Clearing or compacting under it would
    cut it off.
  - **The mail hand-off.** The outbox owns delivery once a message is queued for another machine. A second state
    would duplicate the forwarder's record. A dangling link is the normal shape of a team that lives on another
    machine.
  - **The disk alarm.** The tool measures and agents never do, so the alarm goes only to the people who act on it.
    The 2 h re-arm is D407's rule, carried over: it outlasts a Time Machine snapshot.
- **The forward deadline needs a key.** §28 step 3 says each team sets its own deadlines in its manifest, and
  15 s is the default.

## Owed in code (FIX-FORWARD, not spec)

- **hooks:** `lib/dan/hooks/zone_guard/jin_off_refusal.py:12` keeps its own `--help`/`-h` set. It should read
  `CCJIN_INFO` (the spec's "kept once" line, and house rule 1).
- **buildq:** slot admission (`lib/dan/buildq/slot/jin_off.py:45`) counts an info flag before the verb, and for `run`
  anywhere before `--`. It should apply the position rule above.
- **loop:** `[v2] forward_timeout_s`, default 15, read by `lib/dan/cli/forward.py` (#19).

## Not folded here

- **yvvvxmuq#4** (HELD ON PURPOSE, and a held reason silencing STALLED WAIT). It waits for Bob, as Kong asked. The
  code stays as it is meanwhile.
- **yvvvxmuq#24** (the 120 s No for Edit, Write, WebFetch and MCP dialogs). It waits on Bob's `Q-dan-prompt-scope`.
- **yvvvxmuq#40** (Dan 2.x's tab layout). It is Bob's call for 2.x, and nothing changes in 1.x.
- **yvvvxmuq#39.** It is already in the spec. SPEC v5.5 §27 step 6 has Bob's four groups (#42261, ADR 0172), so the
  finding read lines that ADR 0172 replaced.
