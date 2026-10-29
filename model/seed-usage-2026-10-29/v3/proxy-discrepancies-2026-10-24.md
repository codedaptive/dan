# Proxy spend numbers compared with the transcripts (2026-10-24)

The proxy table you pasted covers the recorder window, which started 10-19 15:09 (the start date comes from `usage/proxy-2026-10-22.json`). I added up every Claude Code transcript on this Mac over the same window. That is all 8,456 files under `~/.claude/projects` changed since 10-18, covering every team and every other project. I read only the numbers. I did not open or touch the proxy's code or its configuration.

Commands (run from the outputs folder): `python3 -I spend.py` and then `python3 -I agg.py`. Both write their output beside the scripts. The table below is the `proxy_compare` section of `spend.json`.

## Tokens, proxy against transcripts (since 10-19 15:09)

| Model | Proxy uncached in | Transcript uncached in | Proxy cache read | Transcript cache read | Proxy cached share | Transcript cached share | Proxy $ | Transcript $ |
|---|---|---|---|---|---|---|---|---|
| gpt-6.1-sol | 137.8M | 463.3M | 3,700M | 1,890M | 96% | 80% | 915 | 1,306 |
| gpt-6-astra | 23.8M | 131.0M | 606M | 207M | 96% | 61% | 1,042 | 1,657 |
| gpt-6-luna | 45.3M | 152.1M | 381M | 73M | 89% | 33% | 13 | 19 |
| claude-opus-5-5 | 51.3M | 0.2M | 13,084M | 9,792M | | | 7,395 | 6,414 |
| claude-sonnet-5-5 | 33.5M | 0.1M | 9,658M | 3,291M | | | 2,823 | 1,315 |
| claude-haiku-5-5 | 0.16M | 0.1M | 4,409M | 3,403M | | | 509 | 120 |

## 1. Codex models: the proxy and the transcripts disagree on cache hits

> **Correction (10-25).** The low cache figures below are from 10-18 to 10-23. From 10-24 00:18 onward, Codex calls in the transcripts cache well. Counting each run's later calls only, and leaving out its first call (which is always uncached):
> - Sol coder: 97.4% of input from cache, over 8,766 calls.
> - Astra reviewer: 97.1%.
> - Luna mapper: 93.6%.
> - Sol pre-flight and test writer: 96–98%.
>
> The figures come from `codexperf.py`. Something changed between 10-23 and 10-24, and I don't know what. Bob also notes that much of the proxy's Codex traffic is training-data labeling and one-shot Q&A, which isn't in these transcripts. So this is no longer a current problem, and it was never clearly a proxy error.

The proxy reports that 89–96% of Codex prompt tokens were cache hits. The usage that the proxy passes back to Claude Code, which is what ends up in the transcripts, shows far fewer:

| Model | Transcript cached share | Calls with a prompt over 20k and zero cache read |
|---|---|---|
| Sol | 80% | 18.7% |
| Astra | 61% | 38.6% |
| Luna | 33% | 54.3% |

For comparison, Claude models miss on about 2% of calls (`probe6.py`). One sample Luna run had three calls in a row where all 120k–180k tokens were read uncached.

Both sets of figures cannot be right. Either the proxy's own record is wrong, or the usage it returns to Claude Code is wrong. If the transcripts are right, Codex prompt caching fails on a large share of calls. That would cost about $2,200 of API-equivalent spend in uncached input, roughly 19% of everything in the transcripts, and it would also use up Codex quota faster. If the proxy is right, my transcript pricing overstates the Codex roles (Sol coder, Astra reviewer and lead) by about 40%.

To settle it, match a single request ID between the proxy log and its transcript line, and compare `cached_tokens`.

## 2. Haiku: a long-context rate on calls that seem too small for it (possible error)

The proxy's Haiku costs work out to blended per-token rates: $1.53 per M for output and $0.033 per M for cache reads. That means the long-context rate was charged on about half of all Haiku tokens. In the transcripts, only 49 Haiku calls had a prompt over 200k tokens. 15,921 had a prompt over 100k.

| Pricing rule applied to the transcript tokens | Haiku $ |
|---|---|
| Long-context rate above 200k | $120 |
| Long-context rate above 100k (what analysis.py assumes) | $320 |
| Proxy | $509, on 36% more tokens |

**I can't settle this one myself. Which threshold is Haiku 5.5's published long-context price?** If it is 200k, the proxy is overcharging Haiku by about 3×. Haiku is a small part of total spend either way.

## 3. One-hour cache writes are charged at the 5-minute rate (small error)

The proxy charges every cache write at $5 per M for Opus, which is the 5-minute rate. Since 10-19 the transcripts contain 98.2M Opus cache writes made with the 1-hour cache, which is charged at $8 per M. That means the proxy understates Opus by about $295. The same applies, on a smaller scale, to Haiku (58.1M) and Sonnet (2.3M).

## 4. The proxy counts more tokens than all the transcripts on this Mac (unexplained)

| Model | Proxy | Transcripts | Ratio |
|---|---|---|---|
| Sonnet | 10.33B | 3.62B | 2.85× |
| Opus | 13.82B | 10.44B | 1.32× |
| Haiku | 5.17B | 3.80B | 1.36× |

The 10-22 note says the proxy recorder has gaps, so it should show fewer tokens than the transcripts, not more. The proxy also records 51M Opus and 33.5M Sonnet tokens of uncached input, while the transcripts show almost none.

Some things could add tokens the transcripts never see:
- Other clients of minillm.local, such as other machines or codex-home.
- Claude Code calls that write no transcript line. There were 2,539 compactions, which summarised 422M tokens in total, plus title calls.
- Retries.

I can't tell which of these it is from here. Until the proxy can split its totals by client or by key, its totals can't be read as "what the teams spent".
