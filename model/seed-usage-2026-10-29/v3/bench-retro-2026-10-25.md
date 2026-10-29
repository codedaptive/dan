# Did the benchmarks predict Sol medium's weakness in the judgment seats? (10-25)

**The seats that failed:** request-lead, preflight-checker and zone-coordinator, on Sol medium.

**How they failed:**
- **The lead and pre-flight** turned doubts into RED or "ruling required" and stopped the line:
  - leads completed 29% of runs, against Opus medium's 81%;
  - pre-flight returned RED 26–29% of the time, against Opus's 11%.
- **The coordinator** left out of its briefs the steps an experienced coordinator adds.

## The benchmark data we had (AA, 10-25)

| Model | II | Terminal-Bench | AutomationBench | GDPval (deliverables) | Briefcase (deliverables) | GDP.pdf (long docs) | Codebase Q&A (max only) |
|---|---|---|---|---|---|---|---|
| sol-6.1-medium | 48 | 48 | 62.6 | **1450** | **1359** | 30 | (60 at max) |
| sol-6.1-high | 50 | 51.5 | 64.5 | 1512 | 1465 | 32 | |
| sol-6.1-xhigh | 51 | 54 | 66.6 | 1539 | 1502 | 31.8 | |
| sonnet-5.5-high | 47 | 44 | 59.4 | 1548 | 1635 | 25.2 | (64 at max) |
| opus-5.5-medium | 51 | 52.5 | 61.2 | 1585 | 1622 | 25.6 | (66 at max) |

## Yes, it did predict the weakness, and I under-weighted it

**On the scores I leaned on, Sol medium looked equal or better:**
- the overall index: 48, against Sonnet high's 47;
- Terminal-Bench (terminal work): 48, against 44;
- AutomationBench (tool use): 62.6, against 59.4.

**On the scores that measure judgment and written work, it was far behind:**
- GDPval: 98 below Sonnet high and 135 below Opus medium;
- Briefcase: **276 below Sonnet high** and 263 below Opus medium. That is the largest gap in the table.

Writing an order, ruling on AMBER against RED, and deciding what a brief must contain are deliverable-quality work.

**I did flag the risk.** The decisions file says, in D1, "GDPval lower, so check the quality of its briefs", and in D2, "Risk: II 48 is below the previous Opus medium". But I let the cost advantage win in seats where judgment gates everything downstream.

**Repo awareness** is what codebase Q&A measures, and AA reports that only at max: Sol 60, Sonnet 64, Opus 66. That fits the coordinator leaving steps out of its briefs, but there is no figure for Sol at medium.

## What the benchmarks predict for Sol high and xhigh

| Model | GDPval against Sonnet high | GDPval against Opus medium | Briefcase against Sonnet high | Briefcase against Opus medium |
|---|---|---|---|---|
| sol-6.1-high | −36 | −73 | −170 | −157 |
| sol-6.1-xhigh | −9 (about equal) | −46 | −133 | −120 |

- **Sol xhigh** about closes the GDPval gap to Sonnet high, but stays well behind on Briefcase. It is also at or above both Claude models on terminal work, tools and long documents.
- **Sol high** stays clearly behind on both deliverable scores.

**Prediction to test:** Sol xhigh may hold up as lead and pre-flight, getting near Sonnet high's level of judgment. Sol high probably won't. If even xhigh fails, Sol shouldn't hold these seats at any effort.

## Lesson for the roster

For seats that gate other work (lead, pre-flight, coordinator, reviewer), the floor must include the deliverable scores (GDPval and Briefcase), not only the index and terminal work. Proposed floor for those seats: **GDPval ≥ 1540** (Sonnet high level).
