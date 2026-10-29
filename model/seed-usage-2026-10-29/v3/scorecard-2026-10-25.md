# Scorecard: Bob's specification against Claude's overrides (10-25)

## What each column means

| Column | What it is |
|---|---|
| Bob's spec | models.xlsx: the hand-tuned picks |
| Claude's override | the v3 roster, where it differed from Bob's spec |
| What ran | as installed 03:34. The request lead changed at 07:04 |
| Evidence | runs from 03:34 to 11:15, on the wire after about 05:00, from vreview.out, pfF.out and handback.out |

A note on "untested": the fallbacks have never run. The proxy is in direct mode, so nothing fell back.

## The four situations

### 1. Bob's spec worked

| Role | Bob's pick | Evidence |
|---|---|---|
| mechanical-coder try 1 | haiku-5.5-high | 30 runs, $0.04, 3.0 min |
| port-coder try 2 | sol-6.1-xhigh | 12 runs, $0.27, 8.0 min |
| port-mapper | haiku-5.5-medium | 93 runs, $0.04, 3.7 min |
| test-writer | haiku-5.5-xhigh | 17 runs, $0.07, 7.3 min |
| test-runner (primary) | haiku-5.5-low | 115 runs, $0.01, 0.9 min |
| change-reviewer | sol-6.1-xhigh | 51 runs, $0.29, 6.9 min (Opus high: $1.26, 5.1 min). Quality is still open: it caused 3 of the 12 W blocks (FAIL or RESCOPE) |
| repo-orchestrator | sonnet-5.5-xhigh | It ran the team: woke lanes, gave rulings. Staff $ fell from $30–36 to $14–18 an hour. Its quality isn't measured separately |
| designer, spec-guard, security-reviewer, integration-builder | as Bob set them | They ran with no faults seen. They aren't measured separately |

### 2. Bob's spec didn't work

No role yet. One pick broke a rule before it ran: preflight-checker haiku-5.5-xhigh / sol-6.1-low was below Floor 43, so it was overridden (row 4) and never tested.

### 3. Claude's override worked

| Role | Override | Evidence |
|---|---|---|
| port-coder try 1 | sol-6.1-medium (Bob: sonnet-5.5-high) | 19 runs, $0.27, 4.5 min. Sonnet high was $0.88 a coder run on 10-24 |
| mechanical-coder try 2 | sol-6.1-high (Bob: sonnet-5.5-medium/high) | 8 runs, $0.20, 3.0 min (small sample) |
| Process: Codex Plus off, Pro only | | Sol 13.3 s per call against 34.9 s |
| Process: agent-effort guard | | 7 overrides stopped; each coder restarted in about 10 s; no blocks |
| Process: templates (leads build a missing graph; resume by merging) | | No graph blocks after 07:04 (6 before) |

### 4. Claude's override didn't work

| Role | Override | Evidence | What happened |
|---|---|---|---|
| request-lead | sol-6.1-medium primary (Bob: sonnet-5.5-high primary) | 29% complete against 81% for Opus | **Reverted 07:04 to opus-5.5-medium**, which is neither pick: it is the old system's measured choice. Now 72% complete, $1.35 a run |
| preflight-checker | sol-6.1-medium (Bob's picks were below the floor) | Cost and time pass ($0.37, 6.5 min), but RED is 26–29% against Opus's 11%. It caused 5 of 12 blocks | Past the trigger; a change is pending |
| zone-coordinator | sol-6.1-medium primary (Bob: sonnet-5.5-high) | Its briefs left out the steps that the old Opus-written orders gave leads (graph build, merge to resume). Fewer lanes active (11–14 against 18–28), cause not yet known | The briefs were patched in the templates. The role itself is **not proven** either way |

## Not tested yet

| What | Pick |
|---|---|
| Bob's request-lead | sonnet-5.5-high |
| Bob's port-coder try 1 | sonnet-5.5-high |
| port-coder try 3 and mechanical-coder try 3 | 1 run between them |
| comment-reviewer | 3 runs |
| Every fallback | the proxy is in direct mode |
| Effort settings | Bob dials them by hand |

## Reading the result

- **The overrides that failed were all the same kind:** Sol medium in a judgment seat that gates other work (lead, pre-flight, coordinator). Sol is literal: doubts turn into RED and "ruling required", and the line stops.
- **The overrides that worked were Sol in worker seats** that take a clear brief: coders.
- **Bob's spec held** wherever it ran. Its main untested pick is Sonnet high as lead, because Claude's override replaced it before it ever ran.
