# model/reporting: replay-report

Turns one role-tuning round's reviewer-replay runs into the report Bob reads and a blind pack for
Designer-Model's blind read. Defects found come from Designer-Model's blind scorer; this tool's own file + line
matching only proposes candidates, which are shown apart and never counted. Python 3.11+, stdlib only.

## Usage

```
python3 model/reporting/report.py [--runs DIR] [--answers PATH] [--pricing FILE] [--scores DIR]
                                  --out DIR --pack-out DIR [--round NAME] [--seed N]
```

- `--runs`: run folders, default `/private/tmp/rr-results`.
- `--answers`: default `<repo>/model/benchmarks/reviewer-replay/answers/answers.json`, found from report.py's own
  location.
- `--pricing`: model-cost-analysis's `replay-pricing.json` (optional).
- `--scores`: Designer-Model's scorer out dir (optional; see Inputs). Without it every run shows "not yet scored"
  (reason "no --scores given") and the defects-found columns are dashes.
- `--out`: folder for the report and the blind key, created when absent. Refused (exit 2, nothing written) when it
  is the runs dir or inside it, or inside `--pack-out`, or holds a folder named `report-<round>.md` or
  `blind-key-<round>.json`.
- `--pack-out`: required; folder for the blind pack alone, created when absent, so the blind reader can be given a
  folder that holds only the pack (the report names runs by case and verdict, and the key maps blind ids to runs).
  Refused (exit 2, nothing written) when it is `--out` or inside it, or inside the runs dir, or when it already
  exists and holds anything but `blind-pack-<round>.md` (an earlier blind key or report, any other file or folder,
  hidden ones included), or when `blind-pack-<round>.md` there is not a regular file (a folder, a symlink, anything
  else). A missing or empty folder, or one holding only `blind-pack-<round>.md` as a regular file (a re-run of the
  round), is accepted.
- `--round`: name in the output file names, default `round`; the whole value must match
  `[A-Za-z0-9][A-Za-z0-9._-]*` (no trailing newline) and contain no `..`, else exit 2 with nothing written.
- `--seed`: blind pack shuffle seed, default 0.

The folder checks are by file identity (`os.path.samefile` on each existing ancestor), so a symlink or a
case-variant spelling on a case-insensitive volume is refused too. A folder that does not exist yet is taken as its
deepest existing ancestor plus the names below it, compared case-folded (on a case-sensitive volume this refuses a
case-variant pair that would be two folders: a refusal, never a write).

Writes `<out>/report-<round>.md`, `<out>/blind-key-<round>.json` and `<pack-out>/blind-pack-<round>.md`, and
prints their paths. Each file is written to a temp file in its folder and renamed onto its name, so a symlink
already at an `--out` name is replaced, never written through. An input that cannot be read (answers, pricing, the
scorer's `blind-key.csv`) is exit 2 with nothing written.

## Inputs (all read-only)

- `<runs>/<run_id>/`: `result.json` {status, returncode, elapsed_s, fingerprint, case, effort_label},
  `stream.jsonl` (the `system`/`init` event's `model`; the final `result` event's `result` text and `num_turns`).
  The run's text is the `result` text, except when that text is not empty and carries no verdict label
  (`VERDICT_RE` does not match it), and some top-level `assistant` event (no `parent_tool_use_id`, or an empty one) has a text block
  that does: then it is the last such block. A reviewer can end on a postscript written after a background task
  ("The FAIL verdict is unchanged.") with the labelled review earlier. Subagent messages are never used, and an
  empty or non-text `result` stays empty. This matches Designer-Model's `replay_collect.py`, except that it uses
  this package's `VERDICT_RE`, so it agrees with the verdict rule below.
  Only `status == "normal"` runs with a result event are scored. Other statuses, normal runs with no result event,
  and runs whose case has no answer are listed as excluded with the reason; folders with no `result.json` are
  listed as running. The model label comes from the init event, not `modelUsage`, which also lists subagents.
- `answers.json` (schema 1): `answers[case] = {expected_verdict, defects: [{file, lines, what, fix_commit}]}`.
- `replay-pricing.json` (optional): its `runs` rows, joined on `run` == the run folder name: `cost_usd`,
  `cost_complete`, `model_time_s`, `tool_time_s`, and `turns.num_turns` (read but not shown: the report's turns
  come from the result event). Prices are never computed here. Without the
  file, or for a run the file does not list, cost and times show "pending replay-pricing"; a cost with
  `cost_complete` false is marked "(incomplete)".
- The scorer out dir (`--scores`, written by Designer-Model's `replay_collect.py` and `replay_score.sh`):
  - `blind-key.csv`, read with the csv module: columns `blind_id`, `run`, `case`. `run` is the run folder's name
    (our run id). A missing or unreadable file, or a missing column, is exit 2.
  - `scores/<blind id>.json`: the `claude -p --output-format json` wrapper; the scorer's JSON is the wrapper's
    `result` string, possibly in a ```` ``` ```` or ```` ```json ```` fence (a first line starting with ```` ``` ````
    is dropped, and then a last line that is ```` ``` ````). A file with no `result` that has `verdict` and
    `defects` is read as the scorer's JSON itself. A wrapper with `is_error` true is unreadable. A failed call
    leaves only `<blind id>.raw`, which is not a score file.
  - The scorer's JSON: `verdict` PASS, FAIL or none (any case; none is UNKNOWN); `defects`, a list of
    `{n: int, found: bool, where?: str}`, n 1-based in the answer's order; `blocking_outside_answer?`, a list of
    `{finding: str, file?: str}`; `notes?: str`. Anything else makes the file unreadable.

  Each run with an answer is scored or "not yet scored", with one of these reasons: no `--scores` given; no
  blind-key row for the run; more than one row; the row's case differs from the run's; the blind id is not a plain
  name (`[A-Za-z0-9_-]+`; no path is built from anything else); no score file; an unreadable score file (with why);
  a score that does not fit the answer (its defect numbers are not exactly 1..the answer's defect count, each
  once, for the answer in use). That is the only check: the scorer's output does not record which answers file it
  read, so a changed or reordered answers file with the same defect count for the case is NOT detected, and
  `--answers` must be the file the scorer was given. Key rows and score files for runs this report does not score
  are ignored.

## Verdict rule

1. The harness's `VERDICT_RE` (in `replay_report/runs.py`, copied from
   `model/benchmarks/reviewer-replay/extract.py:73`) matches: a verdict
   word containing FAIL or RESCOPE is FAIL; PASS, including PASS WITH FINDINGS, is PASS; any other word (e.g.
   "NOT EXECUTABLE", "BLOCKED") is UNKNOWN, and steps 2-3 are not tried.
2. Else the first case-insensitive occurrence of "verdict" anywhere in a line ("verdicts" included), followed by
   0 to 6 non-word characters, and the rest of that line: "not determined", "undetermined" or "none" is UNKNOWN;
   else FAIL/RESCOPE is FAIL and PASS is PASS; else step 3.
3. Else the first non-empty line, leading `*#_` and spaces stripped: starting FAIL is FAIL, PASS is PASS.
4. Else UNKNOWN. UNKNOWN is never a right verdict.

## Verdict source

Verdict right and false FAIL come from this report's extracted verdict (the verdict rule in replay_report/score.py), for every run with an answer, not from the blind scorer's verdict. Three reasons: it covers runs the scorer has not reached, so verdict right and false FAIL are computed over every answered run, scored or not (defects-found columns use scored runs only); it is a published deterministic rule; and the scorer's verdict rule (PASS WITH FINDINGS is PASS; a blocked or undecided review is none) says the same thing in words. The scorer's verdict (its none read as UNKNOWN) is shown beside ours and every disagreement is listed, as the evidence for revisiting this choice.

## Defects found

A defect counts as found only when a finding names the defect's file (a docs/_public twin counts as the same file) and the same problem: the same wrong behaviour or the same false statement; line numbers may differ. A finding that names only the file, or a different problem in it, credits nothing. Designer-Model's blind scorer decides, reading the case's answer and the run's final message with no model name, cost or run id; defects found is the number of defects it marks found. Runs not yet scored (no --scores, no blind-key row, no score file, an unreadable one, or one that does not fit the answer) are left out of defects-found means.

## Findings rule

A finding starts at a heading (`##` to `####`) or a list item at column 0 (`1.`, `-`, `*`) and runs to the next such starter. A heading is a finding when it is numbered (`### 1.`) or its line and the next 2 non-empty lines of its block (verdict lines passed over) mention a marker (finding, F1/F-1, severity, blocking, critical, high, medium, low, informational); list items under a finding heading are its body. A heading that is only `Findings` is a container. A list item is a finding when it sits under a section label, is numbered, or mentions a marker. A section label is a heading or a bold-only line saying blocking / non-blocking / not blocking / minor / notes (and carrying no finding id, severity or confidence); it is not itself a finding. Text in code fences never starts a finding.

## Blocking rule

A PASS verdict (incl. PASS WITH FINDINGS) blocks nothing. Under FAIL or UNKNOWN, a finding under a non-blocking section label is non-blocking and one under a blocking label is blocking; otherwise its first line and the next 2 non-empty lines of its own block are read with confidence phrases ("high confidence", "Confidence: low") deleted, and the finding is non-blocking when they say non-blocking, not blocking, low, informational, info, note, accepted remainder or pre-existing; every other finding (critical, high, medium, blocking or unmarked) is blocking.

## Candidates (never counted)

Candidates are proposed matches and count nothing. A blocking finding is proposed for an answer defect when any file location cited in its block names the defect's file and its lines come within 5 lines of the defect's lines. A cited path names the file when it is equal to the answer's repo-relative path, is a suffix of it after a `/` (zone-relative paths and bare file names), or ends with `/` + the answer path (absolute paths). Its line list follows a `:`, which may come after a closing backtick or `**` (`` `a.rs`:195 ``). A cited range overlaps when it meets a defect range widened by 5 lines on each side. A file cited with no line number is proposed for every defect in that file, and a defect whose lines cannot be read takes proposals on its file alone. Each defect is listed once, with the first blocking finding proposed for it; a blocking finding proposed for no defect is listed apart. A file and line near a defect do not show that the finding names the same problem, so defects found never come from candidates.

The Verdict source, Defects found, Findings, Blocking and Candidates texts above are the constants
`VERDICT_SOURCE_RULE`, `SCORER_RULE`, `FINDINGS_RULE`, `BLOCKING_RULE` and `CANDIDATE_RULE` in
`replay_report/score.py`, which the report prints; keep the two in step. The verdict rule is the docstring of
`score.py`.

## Per-setup statistics

A setup is a run's fingerprint (agent file + model + effort), labelled `<model> / <effort_label> / <fingerprint[:8]>`.
Per setup: n; scored (k/n, the runs the blind scorer has read); defects found mean, sample stdev ("—" when fewer
than 2 values), min and max, and sum/total, over the scored runs only ("—" when the setup has none scored); false
FAILs (FAIL on a PASS case, 0/1) and verdict right (0/1) mean, stdev, min and max over every run; turns (the result
event's `num_turns`) mean and min–max; cost, model time and tool time (wall) mean and min–max from pricing. A setup
with n < 2 is marked "n < 2: not compared". The header says how many runs are scored and how many are not yet
scored (left out of defects-found means).

The report also has: per setup x case means (defects found over scored runs); a per-run table (our verdict, the
scorer's verdict, whether they agree, defects found/total or "not yet scored", the number of candidates); Verdict
source, with the agreement count and every disagreeing run; Defects found (scorer), each defect found or not with
the scorer's words and notes; Blocking findings outside the answer (scorer); Candidate matches (file + line;
proposed, never counted), `defect n <- finding title` lines and the blocking findings proposed for no defect,
quoted; Not yet scored, each run with its reason; the excluded and running runs; the rules. Every table is followed
by `command: <command> · data: <start> – <end>`, the data range being the earliest and latest run-id stamp of the
runs with an answer.

## Blind pack

Written alone to `--pack-out`. Entries B01..Bnn, assigned by `random.Random(seed).shuffle` of the runs sorted by
run id (same seed and runs, same pack). Each entry has the case, the extracted verdict and the final message, with
these replaced by `[redacted]`: every run id (and any `rr-...<stamp>...` id) and stamp; every fingerprint and any
8+ hex prefix of one; `/private/tmp/rr...` and `/tmp/rr...` paths; each run's model string and base name (the model
without `(...)` and `[...]`); model family words `claude|gpt|opus|sonnet|haiku|codex|gemini|deepseek|glm|qwen|grok`
with the suffix joined to them, and `sol|terra|luna` as whole words; after either, any run of tail elements: a token
set off by a space, tab or hyphen that is a version (starting with a digit or `v` + digit: "Grok 4.7", "DeepSeek V4",
"Sol 6.1") or one of the whole variant words `flash|max|pro|build|mini|turbo|lite|plus|air|nano|ultra` ("Qwen3.8
Max", "Gemini 3.1 Flash-Lite"), or a suffix group `(...)` or `[...]` with no whitespace inside, joined or after one
space or tab ("Sol 6.1 (high)[1m]"). The variant words are taken only in such a tail; elsewhere ("the max value",
"the air is lite") they stay, and a paren group with spaces inside is prose ("Opus (the reviewer) said" keeps
"(the reviewer) said"). The model-string and family passes write a private placeholder, not `[redacted]`; a sweep
then folds each placeholder with the rest of its token joined to it (the same joined suffix a family word takes,
so a full stop survives) and the tail elements and placeholders right after it into one, which becomes
`[redacted]`. So a run model that is a prefix of the name in the text ("glm-5.3" in "GLM-5.3-Flash", "qwen" in
"Qwen3.8 Max") leaves no "-Flash" or "3.8 Max", and "Claude Opus 5.5" is one `[redacted]`; a run id, path or
fingerprint marker is never extended ("[redacted] 3 files" keeps " 3 files"); effort
labels in context (`(<label>)`, `<label> effort`, `effort <label>`, `--effort <label>`), and labels that are not
ordinary words (e.g. `xhigh`) everywhere; ISO timestamps and
`YYYYMMDDTHHMMSSZ` stamps; wall-clock times (`02:29`, `02:29:05`) with an `MM-DD` date directly before one
(`10-30 02:43`); bare ISO dates (`2026-10-30`); dollar amounts. A clock time is not taken after a colon, dot or word
character, so code locations (`sink.rs:12:34`, `` `a.rs`:195 ``, `File.swift:65–66`) stay whole. The id -> run id
key is written to `<out>/blind-key-<round>.json`; the pack names neither the key nor the report.

## Tests

From the worktree root:

```
/Users/bob/devlop/codeteam/bin/zone-tool test --key "one model/reporting" --cached --single --timeout 300 -- /opt/homebrew/bin/python3 -m pytest -q -p no:cacheprovider model/reporting/tests
```

The tests build synthetic run folders and scorer out dirs under pytest's tmp_path and never read `/private/tmp`
or Designer-Model's folders.
