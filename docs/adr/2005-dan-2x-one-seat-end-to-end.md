# 2005: Dan 2.x's step 2 runs one seat through the terminals port

- **Status:** accepted.
- **Date:** 2026-12-17
- **Who decided:** creator asked for the plan on 2026-12-17 (dan-2x #275). The designer made
  the calls listed under Why, inside §6 step 2's line: "start one seat through the port, deliver one message, see its
  turn end from events, stop it". Creator accepted the plan as §11 with this ADR, and set the observation of §11.5
  (dan-2x #278).

## What changed in the spec
- New: §11 "One seat end to end (step 2)" of `docs/design/SPEC-dan-2x-herdr-core.md`.
- §6 step 2 points to §11 and to its done list.
- The header lists step 2 as accepted.

## Why
- **The orchestrator seat of a throwaway team.** Every manifest has one. A staff seat needs no lane folder and no
  zone render. No test ever touches a live team.
- **The launch script is unchanged and keeps the first prompt.** Step 5 rewrites the script. Changing it here would
  mean changing it twice.
- **The address, never the name.** A later run can reuse a name. For this seat, sending to the address takes the
  place of 1.x's check of the process id and birth token.
- **The event stream opens before the start and the send, and `missed` is read with `get`.** Otherwise a turn that
  ends quickly is lost, and the wait never returns.
- **A transport beside `PromptTransport`, picked by the program.** The `Transport` interface exists so that the
  transport can change on its own. Step 4 then switches what the program picks.
- **A contract suite for `Transport`.** House rule 6 asks for one when an interface gets a new implementation. The
  herdr transport stays out of it, because step 9 deletes that transport.
- **A stand-in agent through `CODETEAM_CLAUDE_BIN`.** No test that Jin proves may start a model (dan-2x #30). The
  variable already exists, so the real launch script runs.
- **One observation with a real seat, made by the step 2 lead and not a test Jin proves** (creator, #278). §2
  already shows a `claude-home` turn under hc. A stand-in cannot show two things that steps 4 and 5 build on:
  - whether Claude Code reports its status to hc when the launch script's `bash` starts it;
  - what `/exit` gives.

  The lead hands back the event lines, and the designer records them in §2.
