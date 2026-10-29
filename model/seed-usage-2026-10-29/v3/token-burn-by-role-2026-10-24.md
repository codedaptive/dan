# Where the codeteam burns tokens: by role, activity and task (10-18 16:57 to 10-24 17:20)

**Sources.** I read every Claude Code transcript on this Mac: 8,456 files, 246,153 API calls with duplicates removed, 8,390 runs. Every call is priced at the analysis.py API rates. All dollar figures here are **API-equivalent**. What you actually pay is the plan fees, and by the proxy's own figures those are about 10% of API-equivalent. But the quotas fill in proportion to these numbers, so a cut in them is a cut in how many accounts you need.

**Total:** $11,935 (moot $10,604, aimodel $1,102, other $122, bench $62, forge $44).
**Rate now (period F, from 10-24 00:18):** $143 an hour, about $3,400 a day.

## The six leaks, largest first

These overlap: one call can count under several of them. Don't add them up.

| # | Leak | $ | Share | Main roles involved |
|---|---|---|---|---|
| 1 | Starting prompt re-sent on every call | 5,013 | 42% | All subagents |
| 2 | Same request led again and again | 4,214 | | Request lead and its tree |
| 3 | Cache rebuilt after the session sat idle | 3,219 | 27% | Lanes, Orc, Kong, Designer |
| 4 | Codex prompt caching missing | ~2,240 | 19% | Sol coder and pre-flight, Astra reviewer and lead |
| 5 | Waking up to check, then going back to sleep | ~1,200 + 890 | | Lanes, Orc, Kong, Designer |
| 6 | Effort set higher than the launch scripts and roster say | ~600 at stake | | Orc, Kong, Designer |

### 1. The starting prompt is re-sent on every call: $5,013 (42%)

A typical subagent starts each call at 39k–48k tokens before it does any work. That prompt is re-read on every one of its calls.

**Request lead.** The first prompt is 39k tokens, and this is roughly what fills it (sizes estimated from character counts):
- the agent file, about 14k tokens;
- CLAUDE.md plus all 13 `team/claude/rules/*.md` files, about 15k;
- tool schemas, about 7k, including 10 MOOTx01 memory tools.

**Test runner** (Haiku low, told to "run ONE make command"): its first prompt is 48.6k tokens. It gets the full CLAUDE.md for the AriaMcpKit zone (58k characters), plus the rules for Swift, Rust, Make, search tooling, gates and house style.

**Sol port-coder.** Nine skills are preloaded before it starts: blast-radius, graft, tdd, pre-commit, self-review, commit-identity and others. That is about 20k tokens. On top of that it gets a list of agent types of about 4k tokens.

Re-sent starting prompt by role:

| Role | Re-sent starting prompt | Total spend on prompts | Starting prompt size (median) |
|---|---|---|---|
| Request lead | $989 | $2,044 | 39k |
| Port-coder | $677 | $1,211 | 39k |
| Change reviewer | $665 | $1,396 | 45k |
| Pre-flight | $590 | $1,171 | 39k |
| Orchestrator | $344 | $683 | 67k |
| Designer | $276 | $410 | 84k |

### 2. The same request is led again and again: $4,214

There were 380 named requests.
- The first request lead on each cost $2,537 in total.
- 436 further lead launches on the same requests cost $4,214.
- 176 requests had two or more leads, and 13 had eight.
- 573 of the 816 lead runs ended without the lead itself committing. They cost $4,275 and ran a median of 49 minutes.
  - Caveat: coders sometimes commit in place of the lead, so a run with no lead commit isn't always a failure.
- The work orders show why leads were relaunched: "a previous lead hung and left nothing committed", "Restart 08:15 / Restart 11:00 sections", "two earlier dispatches".

### 3. The cache is rebuilt after the session sits idle: $3,219 (27%)

When a session waits more than 5 minutes, its cache expires. The next call then re-writes the whole context at the cache-write price, which for Sonnet is 25 times the read price.

| Session | Cache rebuilds | Cost of rebuilds | Role's total spend |
|---|---|---|---|
| Zone coordinators | 2,859 | $622 | $999 (62%) |
| Orchestrator | 427 | $251 | |
| Designer | 239 | $189 | $479 |
| Kong | 377 | $170 | |

The standing sessions together lose about $1,600 to this. They wait on leads and tests that take longer than 5 minutes, then wake up to a cold cache holding 97k–156k tokens.

### 4. Codex prompt caching is missing: about $2,240 (19%) in uncached input

Calls that had a prompt over 20k tokens and got no cache read at all:

| Model | Share of calls |
|---|---|
| Sol | 19% |
| Astra | 39% |
| Luna | 54% |
| Claude models | about 2% |

The proxy's own figures disagree with this. See `proxy-discrepancies-2026-10-24.md`. The proxy is out of scope for me, so all I've done is report the numbers.

### 5. Waking up to check, then going back to sleep: about $1,200 in loop calls, plus $890 in idle wakes

- `codeteam watch/inbox/tick` loop calls cost $1,209 (10% of all spend): lanes $335, Orc $276, Kong $171, Designer $151, aimodel Orc $98.
- Turns where a task notification woke the session and it did no work (no edit, spawn, test, commit or message) cost $892. The lanes had 1,755 such turns and the Orc 1,083.

### 6. Effort is set higher than the launch scripts and roster say

- The Orc's launch script says `--effort high`. Its transcript shows 1,636 xhigh turns out of 2,339.
- Kong (spec guard) and Nagatha (integration builder) are opus-medium agents, but they are launched at `--effort high`, and their transcripts show xhigh turns.
- Output is only 16% of all spend, so effort is a smaller lever than items 1–5. Orc xhigh ($489), Kong xhigh ($347) and Designer xhigh ($373) are what's at stake.

## By role (all periods)

| Team / role | $ | Share | Calls | Average prompt |
|---|---|---|---|---|
| moot request lead | 2,294 | 19% | 26,638 | 88k |
| moot change reviewer | 1,643 | 14% | 14,511 | 91k |
| moot port-coder | 1,478 | 12% | 33,972 | 94k |
| moot pre-flight | 1,388 | 12% | 22,784 | 89k |
| moot zone coordinators | 999 | 8% | 23,643 | 97k |
| moot orchestrator | 810 | 7% | 12,090 | 156k |
| moot Kong (spec guard) | 641 | 5% | 9,548 | 130k |
| moot designer | 479 | 4% | 4,774 | 156k |
| aimodel lab lanes | 334 | 3% | 9,216 | 121k |
| aimodel workflow subagents | 307 | 3% | 3,831 | 71k |
| moot tooling lane | 253 | 2% | 3,654 | 112k |
| aimodel orchestrator | 249 | 2% | 3,172 | 128k |
| Haiku roles: coder, tester, mapper, runner | 242 together | 2% | 59k | |

The biggest role, model and effort combinations:

| Role, model and effort | $ | Calls | $ per call |
|---|---|---|---|
| Lead, Opus medium | 1,557 | | |
| Zone coordinator, Sonnet high | 999 | | |
| Pre-flight, Opus medium | 952 | | |
| Change reviewer, Astra xhigh | 906 | 2,810 | $0.32 |
| Change reviewer, Opus high | 429 | | $0.06 |
| Lead, Astra xhigh | 738 | | |
| Port-coder, Sol xhigh | 605 | | |

## By activity (what each call did)

| Activity | $ | Share |
|---|---|---|
| Reading and searching through bash (grep, cat, sed, ls) | 2,703 | 23% |
| Running tests | 1,862 | 16% |
| codeteam loop | 1,209 | 10% |
| Other bash | 928 | 8% |
| git reads | 868 | 7% |
| Read tool | 810 | 7% |
| Scripts | 641 | 5% |
| Text-only end of turn | 596 | 5% |
| Spawning agents | 480 | 4% |
| Editing | 414 | 3% |
| Wait or poll | 328 | 3% |
| MOOTx01 memory calls | 238 | 2% |

Only 3% of spend goes to edits. Most of the money goes to re-reading context around reads, tests and loop checks.

## By task

- Requests: 434 named requests in moot, worth $7,223.
  - Median $7.79 per request, 90th percentile $33, largest $275 (aria-mcp-test-truth, eight leads).
- Spend inside a task: lead 32%, change reviewer 23%, port-coder 20%, pre-flight 19%. Everything else is about 1% each.
- Period F (from 10-24 00:18): 204 tasks, $1,343, 201 lead launches. The test-migration tasks cost $15–27 each.

## What would cut the most (estimates on this window, not tested)

1. **Trim the starting prompt per role.** Bringing a subagent's starting prompt from about 40k down to about 15k would save around $2,000.
   - Runners, testers and mappers don't need the 13 rule files or a 58k-character zone CLAUDE.md.
   - Coders don't need 9 skills preloaded.
2. **Find out why leads are relaunched.** Halving the relaunches would save around $2,100.
3. **Stop standing sessions from rebuilding a cold cache when they wake.** That is about $1,600 now. Options are fewer and batched wakes, a 1-hour cache for standing sessions, or a smaller context while they sleep.
4. **Codex caching.** If it really is missing, about $2,200 can be recovered. That is the proxy session's area.
5. **Effort.** Hold the Orc, Kong and Designer at the effort the roster says.

## Choices I made without you

- **Haiku long-context price.** I priced it above 200k tokens. analysis.py uses 100k. Haiku costs $120 under the 200k rule and $320 under the 100k rule, so this doesn't change the ranking.
- **End of period E.** I put it at 10-22 20:00 as a guess. G (halt and rebuild) runs from there to 10-24 00:18, and F from then on.
- **Kong and Nagatha's role names.** I fixed the swap: Kong is the spec guard and Nagatha the integration builder, as their role files say. analysis.py itself is unchanged.
- **Token sizes.** Tool-result sizes are estimated as characters ÷ 4. The real counts are about 1.45 times that. Only the carry split depends on this; the dollar totals don't.
- **How I ran it.** The Mac shell tool runs at background priority, and with the machine at load around 100 it barely moved. So I ran the scripts in Terminal tabs, which opened several Terminal windows. The scripts were read-only and limited to 6 worker processes.

## Commands

All scripts are in the outputs folder.
- `python3 -I spend.py` scans all the transcripts and writes calls.pkl.
- `python3 -I agg.py` writes spend.json and runs.pkl.
- `rep1.py`–`rep4.py` print the tables above. Their outputs are `rep*.out`.
- `probe3.py` / `probe4.py` show what goes into the starting prompt.
- `probe6.py` gives the Codex cache pattern and the lead relaunch figures.
