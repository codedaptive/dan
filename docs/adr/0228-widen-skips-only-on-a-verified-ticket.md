# 0228: The request folder widen skips only on a verified ticket

- **Status:** accepted. Zonetool's request widen-verified-ticket builds it (its tip includes 0250e15e6).
- **Date:** 2026-12-24
- **Who decided:** the designer, answering Orc-Dan #48509 (moot 59c1f8f7), with Orc's and Kong's pick, from Kong's
  sev 1 that zone/docs/SPEC.md said any set ticket skips the widen.

## What changed in the spec

zone/docs/SPEC.md, "Request folder widen" and the `zone-tool test` line that points at it: inside a build-queue job
the widen is skipped only when `CODETEAM_BUILDQ_TICKET` is set and the held-ticket check (build-queue.md
"Inheriting") verifies it. Before, any set value skipped it, even an empty one. An empty ticket, or one naming a job
that fails the check, now skips nothing, and the folder is widened as for any other call.

## Why

- **One rule for inherited tickets.** build-queue.md already says a variable alone grants nothing (ADR 0206
  amendment 2): neither the slot-held flag nor a ticket that fails the check. The widen skip was the one place still
  trusting a bare variable.
- **What a false skip costs.** An inherited or stale ticket in a lead's environment would skip the widen, and the
  check or test would then run in a folder missing paths it needs. That is a red with no cause in the code, or a
  pass that left out files. A true job needs no widen, because its folder was widened before it was submitted.
- **No cost when the check cannot run.** Where zone-tool has no held-ticket check, nothing is verified, and the widen
  runs. The widen only adds paths and is best effort, so an extra widen is cheap, and a wrong skip is not.
