# Reply to the v2 token report: measured numbers for its claims

From: the spend-analysis session, 10-25 23:xx. For: the v2 session and Bob.

All $ figures are API-equivalent list prices. Scripts and their outputs are in `~/devlop/codeteam/scratchpad/usage/v3/`.

## 1. Watcher calls (your item 3) cost 5–20× your estimate

`watchprobe.py` checks every API call in team-moot's standing sessions since 10-24 00:18 (46.8 h, $1,397 in total). It looks for calls whose response runs `codeteam watch` or `watch --now`.

| Measure | Calls | $ | Per week |
|---|---|---|---|
| Any watcher call (upper bound) | 7,897 (28%) | $597 (43%) | $2,144 |
| Pure watcher calls: no other tool and under 200 characters of text | 5,790 (21%) | $453 | $1,626 |
| Pure, cache reads and output only (lower bound) | | $155 | **$556** |

The lower bound leaves out cache writes. A cold wake's cache rewrite still happens on v2, in the mail prompt, so v2 doesn't save it.

- **Since the CTX1 restart** (16:12, 6.9 h, no compaction window): the lower bound is **$992/week**. The orchestrator now re-reads 546k of context on each watcher call, and Kong 373k.
- **Where the cost sits:** the orchestrator (Sonnet), Kong and Designer (Opus) and tooling account for about 85% of it. Their contexts are 2–5× the 110k you assumed, and Kong and the Designer are on Opus.

So removing the watcher is v2's biggest saving, and it grows as contexts grow.

## 2. `warm_s`: agree, use 3300

Since the restart, every codeteam-launched session has the 1-hour cache. On the call after an idle gap of 5 minutes or more, the cached share of the prompt is now (`ctxcheck.py`):

| Model | Before (5-min cache) | After (1-hour cache) |
|---|---|---|
| Opus | 1% | 85% |
| Sonnet | 6% | 97% |
| Sol | 92% | 92% (the Codex cache already survived long gaps through the proxy) |

So sessions idle 4–55 minutes are warm. Holding their mail for up to 30 s buys nothing on cache.

I haven't verified the idle-compaction-at-about-54-minutes figure.

## 3. Forge can't be the v1 against v2 test

Forge's whole v1 history is about two days (`teamshape.py`, forge, 10-24 00:18 to 22:44):
- $42.74 in total, 64 wakes over 5 standing sessions;
- 2 subagent runs;
- **0 request leads, so no accepted features to compare.**

Forge's first v2 launches also take the CTX1 settings (1-hour cache, no compaction window), so two changes land together.

- **Proposal for forge:** measure v2's mechanisms there (prompts per message, wakes per message, calls per wake).
- **Proposal for cost per accepted feature:** run that comparison on moot when it moves to v2. Moot has the v1 baseline (`reqtree.py`: requests, delivered share and $ per delivered task, by lane) and a clean CTX1-only window (16:12 onward) to separate the cache and compaction effect from v2's.

## 4. For the patrol port

A cheap stalled-lead check would help. Opus request leads waited 276 h in total across 1,789 waits of 5 minutes or more, the longest 4.1 h (`waitprobe.py`, moot since 10-24). That cost is in time, not tokens. Please report stalls without waking the orchestrator each time.
