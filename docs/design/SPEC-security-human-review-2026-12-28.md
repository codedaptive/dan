# SPEC: human review of agent-reported security concerns (Dan 2.x)

- Status: designed, not built. Scheduled by the Director in the feature backlog; it does not interrupt replacement
  readiness. Nothing here changes a live release rule until it is built and a team opts in.
- Asked for by: Bob, 2026-12-28, through creator #18448. Owner: Designer-Dan2x. ADR 2078.
- Scope: Dan 2.x only. No Dan 1.x or MOOT work.

## 1. The option

A repository opts in with one manifest key, `[security] human_review = true`. Off (the default), every path keeps
today's behaviour: zone/docs/SPEC.md's security fix-forward (`security_fix_forward`, the SECURITY NOTE routing) and
SPEC v5.5 §12's release refusal (ADR 0119) are unchanged.

## 2. Intake

With the option on, every agent-reported security concern goes to one private, durable review queue, whatever path it
came by: an audit, a change review or Kong's check, a post-landing report, the security reviewer, or an import from
an agent. Severity never bypasses the queue.

- **What a report holds:** the affected behaviour, the circumstances, the expected behaviour, the observed evidence,
  the location (file:line), the reporting agent and seat, and the time.
- **Once only.** A report is keyed by its content and source. A restart or a duplicate delivery adds nothing.
- **Duplicates are linked, never merged away.** Reports from different lanes or languages that a human or the tool
  links keep their originals.
- **Private.** The queue lives in the team's private records. No report text reaches a public log, a published
  commit message or release notes.

## 3. Human decisions

Only an authorized human decides. A seat, a role, a team process or an agent's statement that a human approved is
never a decision. An agent may add evidence, explain the impact, recommend a priority and ask for urgent attention.

A decision records the reviewer, the time, the rationale and the scope, and holds three separate answers, which one
action may give together:

1. **Classification:** expected behaviour, duplicate (of which report), ordinary bug, or confirmed security issue;
   or rejected.
2. **Work:** whether work may start, and what work. Only work a human authorizes enters the implementation queue.
   A confirmed issue may be deferred.
3. **Release impact:** none, or an explicit hold on a named release.

Reclassifying, dropping, submitting a fix or replaying a message never moves a report out of pending. A decision
persists across restarts.

## 4. While a report is pending

No work order, fix request or SECURITY NOTE is made from it, no product behaviour is restricted, and none of its
details is published. Pending reports do not stop development.

## 5. Release (a design proposal for review; ADR 0119 stands as built)

On an opted-in repository, SPEC v5.5 §12's `release` refusal counts what humans decided, not what agents reported:

- It refuses a release that a human decision explicitly holds, naming the decision.
- A pending report alone does not refuse a release.
- A decision to defer work is not a release waiver; a confirmed issue with no release answer is shown in the release
  output for the publisher, and the release proceeds only as the repository's release policy says.
- Every other release check stays as it is.

On a repository that has not opted in, ADR 0119's refusal of open security findings is unchanged.

## 6. Acceptance (synthetic data only)

1. 23 synthetic concerns arrive from several agents: all are in the private queue; no repair starts; a restart or
   a duplicate delivery adds nothing.
2. A human classes 21 as ordinary bugs and two as security issues, none holding a release: only the work the human
   authorized is scheduled. The same flow rejects a report, and holds a named release.
3. An agent tries to approve or reclassify its own report: it stays pending. A human decision survives a restart and
   names its reviewer.
4. A repository that has not opted in behaves as configured. No private detail appears in public logs or release
   notes.
