# The effort cost/time curve on the Claude line-up (and Sol), 10-25

**Bob's hypothesis.** The lower a model's intelligence, the more tokens and time it burns at higher effort to reach the same behaviour. Sonnet and Haiku at max eat time and tokens but get the job done. On a small job the overhead stays small, so it can still be a cost win.

**Sources.**
- **Our runs.** These come from `calibration.csv`, built by `calibrate.py`. I compared the same seat, the same model and the same era. The multipliers are against the lowest effort measured in that seat.
- **AA.** These are models.csv's cost and minutes per task, and AA's coding-agent figures at max effort.

## Measured in our system: each step up, relative to the lowest effort in the same seat

| Seat | Model | Effort step (index change) | Tokens per run | Minutes per run | $ per run |
|---|---|---|---|---|---|
| test-runner | Haiku | low → medium (+5) | ×1.6 | ×2.5 | ×1.3 |
| test-runner | Haiku | low → **max** (+14) | **×4.7** (0.12M → 0.57M) | ×4.5 (0.8 → 3.5 min) | ×6.5 ($0.006 → $0.039) |
| port-mapper | Haiku | medium → xhigh (+7) | ×1.7 | ×3.2 | ×2.4 |
| port-mapper | Haiku | medium → **max** (+9) | **×9.3** (1.2M → 11M) | **×57** (2.8 → 159 min) | ×25 ($0.04 → $0.89) |
| mechanical-coder | Haiku | medium → xhigh (+7) | ×3.0 | ×5.0 | ×2.5 |
| port-coder | Sonnet | high → xhigh (+5) | ×1.7 | ×1.6 | ×1.4 |
| change-reviewer | Opus | medium → high (+3) | ×1.2 | ×1.5 | ×1.4 |
| port-coder | Opus | medium → xhigh (+5) | ×2.1 | ×0.9 | ×2.2 |
| port-coder | **Sol** | medium → xhigh (+3) | **×0.6** | ×1.1 | ×0.8 |

The max rows are small samples: port-mapper has 5 runs and test-runner 211.

## AA's figures

**Cost and minutes per task, per effort step:**

| Model | medium → high | high → xhigh | xhigh → max |
|---|---|---|---|
| Haiku | $ ×1.7, min ×1.6 | $ ×1.6, min ×1.5 | $ ×1.7, min ×1.4 |
| Sonnet | $ ×1.8, min ×1.8 (+6 index) | | |
| Opus | $ ×1.4, min ×1.3 (+2.4 index) | $ ×1.9, min ×1.9 (+2.4 index) | |

**Coding agent at max, inside Claude Code:**

| Model | Tokens per task | Minutes | Turns | $ per task |
|---|---|---|---|---|
| Sonnet | 24.1M | 80 | 233 | 13.30 |
| Haiku | 16.1M | 71 | 114 | 2.67 |
| Opus | 14.5M | 61 | 146 | 11.42 |
| Fable 5.1 (with fallback) | **6.0M** | **35** | **42** | 11.53 |

Fable, the model trained as an orchestrator, does the same class of work with less than half the tokens and turns.

## What the data says

1. **Your hypothesis holds for the Claude line-up.**
   - Per effort step, Haiku's token and time multipliers are the largest: up to ×3 tokens and ×5 time from medium to xhigh.
   - Sonnet comes next: ×1.7 from high to xhigh.
   - Opus has the smallest: ×1.2–2.1.
   - At max, AA puts Sonnet and Haiku above Opus on tokens per task, and Fable far below all of them.
2. **Max scales with the job, not by a fixed factor.**
   - On the test runner, a tiny job, max was ×4.7 tokens and still only $0.04 and 3.5 minutes. **That is the small-job cost win you describe.**
   - On the port-mapper, a small-to-medium job, max went to ×9 tokens and ×57 time: 159 minutes for work Haiku medium does in about 3.
   - So max's overhead grows faster than linearly with the size of the job. The rule needs a size limit.
3. **Sol runs the other way.** xhigh used fewer tokens than medium in the same seat (×0.6) at about the same time. Sol spends its extra effort thinking, not on more turns. That is another sign that the effort ladder is vendor-specific.

## A working rule to test

**Haiku or Sonnet at high effort is a cost win only when the job is small at its lowest effort.**
- Use the job's tokens per run at low or medium as the measure of its size.
- **Proposed limit:** about 0.3M tokens and 2 minutes at low or medium.
  - Below it: a Haiku or Sonnet step up costs cents.
  - Above it: the tokens and time multiply, so step up to a smarter model instead of a higher effort.

## Gaps to fill so the ladder can be checked across the Claude line-up

| Model | Missing in our data |
|---|---|
| Haiku | high and xhigh in a tiny seat (test-runner). Low is not in the mapper |
| Sonnet | low, medium and max in any one seat |
| Opus | low; and high and xhigh in a non-coding seat |

Cheapest way to fill them: a ladder sweep in the **test-runner** (tiny) and **port-mapper** (small) seats:
- Haiku low → medium → high → xhigh → max;
- Sonnet low → medium.

Each step needs at least 40 runs.
