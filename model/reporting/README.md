# model/reporting: replay-report

Turns one role-tuning round's reviewer-replay runs into the report Bob reads and a blind pack for
Designer-Model's blind read. Python 3.11+, stdlib only.

## Usage

```
python3 model/reporting/report.py [--runs DIR] [--answers PATH] [--pricing FILE] --out DIR [--round NAME] [--seed N]
```

- `--runs`: run folders, default `/private/tmp/rr-results`.
- `--answers`: default `<repo>/model/benchmarks/reviewer-replay/answers/answers.json`, found from report.py's own
  location.
- `--pricing`: model-cost-analysis's `replay-pricing.json` (optional).
- `--out`: output folder, created when absent. Refused (exit 2, nothing written) when it is the runs dir or inside
  it, decided by file identity (`os.path.samefile` on each existing ancestor), so a symlink or a case-variant
  spelling on a case-insensitive volume is refused too.
- `--round`: name in the output file names, default `round`; the whole value must match
  `[A-Za-z0-9][A-Za-z0-9._-]*` (no trailing newline) and contain no `..`, else exit 2 with nothing written. `--seed`: blind pack shuffle seed, default 0.

Writes `<out>/report-<round>.md`, `<out>/blind-pack-<round>.md` and `<out>/blind-key-<round>.json`, and prints
their paths. Each file is written to a temp file in `<out>` and renamed onto its name, so a symlink already at
that name is replaced, never written through.

## Inputs (all read-only)

- `<runs>/<run_id>/`: `result.json` {status, returncode, elapsed_s, fingerprint, case, effort_label},
  `stream.jsonl` (the `system`/`init` event's `model`; the final `result` event's `result` text and `num_turns`).
  Only `status == "normal"` runs with a result event are scored. Other statuses, normal runs with no result event,
  and runs whose case has no answer are listed as excluded with the reason; folders with no `result.json` are
  listed as running. The model label comes from the init event, not `modelUsage`, which also lists subagents.
- `answers.json` (schema 1): `answers[case] = {expected_verdict, defects: [{file, lines, what, fix_commit}]}`.
- `replay-pricing.json` (optional): its `runs` rows, joined on `run` == the run folder name: `cost_usd`,
  `cost_complete`, `model_time_s`, `tool_time_s`, and `turns.num_turns` (read but not shown: the report's turns
  come from the result event). Prices are never computed here. Without the
  file, or for a run the file does not list, cost and times show "pending replay-pricing"; a cost with
  `cost_complete` false is marked "(incomplete)".

## Verdict rule

1. The harness's `VERDICT_RE` (copied from `model/benchmarks/reviewer-replay/extract.py:73`) matches: a verdict
   word containing FAIL or RESCOPE is FAIL; PASS, including PASS WITH FINDINGS, is PASS; any other word (e.g.
   "NOT EXECUTABLE", "BLOCKED") is UNKNOWN, and steps 2-3 are not tried.
2. Else the first case-insensitive occurrence of "verdict" anywhere in a line ("verdicts" included), followed by
   0 to 6 non-word characters, and the rest of that line: "not determined", "undetermined" or "none" is UNKNOWN;
   else FAIL/RESCOPE is FAIL and PASS is PASS; else step 3.
3. Else the first non-empty line, leading `*#_` and spaces stripped: starting FAIL is FAIL, PASS is PASS.
4. Else UNKNOWN. UNKNOWN is never a right verdict.

## Findings rule

A finding starts at a heading (`##` to `####`) or a list item at column 0 (`1.`, `-`, `*`) and runs to the next such starter. A heading is a finding when it is numbered (`### 1.`) or its line and the next 2 non-empty lines of its block (verdict lines passed over) mention a marker (finding, F1/F-1, severity, blocking, critical, high, medium, low, informational); list items under a finding heading are its body. A heading that is only `Findings` is a container. A list item is a finding when it sits under a section label, is numbered, or mentions a marker. A section label is a heading or a bold-only line saying blocking / non-blocking / not blocking / minor / notes (and carrying no finding id, severity or confidence); it is not itself a finding. Text in code fences never starts a finding.

## Blocking rule

A PASS verdict (incl. PASS WITH FINDINGS) blocks nothing. Under FAIL or UNKNOWN, a finding under a non-blocking section label is non-blocking and one under a blocking label is blocking; otherwise its first line and the next 2 non-empty lines of its own block are read with confidence phrases ("high confidence", "Confidence: low") deleted, and the finding is non-blocking when they say non-blocking, not blocking, low, informational, info, note, accepted remainder or pre-existing; every other finding (critical, high, medium, blocking or unmarked) is blocking.

## Matching rule

A blocking finding matches an answer defect when any file location cited in its block names the defect's file and its lines come within 5 lines of the defect's lines. A cited path names the file when it is equal to the answer's repo-relative path, is a suffix of it after a `/` (zone-relative paths and bare file names), or ends with `/` + the answer path (absolute paths). Its line list follows a `:`, which may come after a closing backtick or `**` (`` `a.rs`:195 ``). A cited range overlaps when it meets a defect range widened by 5 lines on each side. A file cited with no line number matches every defect in that file (a known looseness), and a defect whose lines cannot be read is matched on its file alone. Each defect counts once however many findings match it; a blocking finding that matches no defect is not counted and is listed apart for the blind read.

The Findings, Blocking and Matching rule texts above are the constants `FINDINGS_RULE`, `BLOCKING_RULE` and
`MATCHING_RULE` in `replay_report/score.py`, which the report prints; keep the two in step. The verdict rule is the
docstring of `score.py`.

## Per-setup statistics

A setup is a run's fingerprint (agent file + model + effort), labelled `<model> / <effort_label> / <fingerprint[:8]>`.
Per setup: n, and for defects found, false FAILs (FAIL on a PASS case, 0/1) and verdict right (0/1) the mean,
sample stdev ("—" when n < 2), min and max; defects found sum/total; turns (the result event's `num_turns`) mean
and min–max; cost, model time and tool time (wall) mean and min–max from pricing. A setup with n < 2 is marked
"n < 2: not compared". The report also has per setup x case means, a per-run table, the unmatched blocking
findings per run (for Designer-Model's blind read), and the excluded and running runs. Every table is followed by
`command: <command> · data: <start> – <end>`, the data range being the earliest and latest run-id stamp of the
scored runs.

## Blind pack

Entries B01..Bnn, assigned by `random.Random(seed).shuffle` of the runs sorted by run id (same seed and runs, same
pack). Each entry has the case, the extracted verdict and the final message, with these replaced by `[redacted]`:
every run id (and any `rr-...<stamp>...` id) and stamp; every fingerprint and any 8+ hex prefix of one;
`/private/tmp/rr...` and `/tmp/rr...` paths; each run's model string and base name (the model without `(...)` and
`[...]`); model family words `claude|gpt|opus|sonnet|haiku|codex|gemini` with their suffix; effort labels in
context (`(<label>)`, `<label> effort`, `effort <label>`, `--effort <label>`), and labels that are not ordinary
words (e.g. `xhigh`) everywhere; ISO timestamps and `YYYYMMDDTHHMMSSZ` stamps; wall-clock times (`02:29`,
`02:29:05`) with an `MM-DD` date directly before one (`10-30 02:43`); bare ISO dates (`2026-10-30`); dollar
amounts. A clock time is not taken after a colon, dot or word character, so code locations (`sink.rs:12:34`,
`` `a.rs`:195 ``, `File.swift:65–66`) stay whole. The id -> run id
key is written to a separate `blind-key-<round>.json`, which the pack never names.

## Tests

From the worktree root:

```
/Users/bob/devlop/codeteam/bin/zone-tool test --key "one model/reporting" --cached --single --timeout 300 -- /opt/homebrew/bin/python3 -m pytest -q -p no:cacheprovider model/reporting/tests
```

The tests build synthetic run folders under pytest's tmp_path and never read `/private/tmp`.
