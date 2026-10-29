# model/: codeteam's model work

Which model each role runs, what it costs, and how we know. Owned by Designer-Model and four lanes of
team-codeteam (Bob, 2026-10-29):

| Folder | Lane | Holds |
|---|---|---|
| `research/` | model-research | new models and providers as they appear, what they claim, what we tried |
| `benchmarks/` | model-benchmarks | runs that measure a model on our own work, with their commands and results |
| `cost-analysis/` | model-cost-analysis | spend: per role, per task, per accepted feature; cache and context costs |
| `reporting/` | model-reporting | the reports Bob reads, and the recurring ones |

`seed-usage-2026-10-29/` is a copy of `scratchpad/usage/` as it was when this folder was made: the spend and model
crew's scripts, data and reports, untracked until now. The lanes sort it into their folders. The original stays where
it is because cron runs `scratchpad/usage/burn.py` every 10 minutes; moving that job is model-cost-analysis's call.

The catalog's `roster.md`, `routing.csv` and `models.csv` (simple-machines-docs/shared/agent_catalog) are where a model
decision takes effect for every product. Designer-Model proposes changes there; Bob approves them.
