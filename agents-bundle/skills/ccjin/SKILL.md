---
name: ccjin
description: Run the checks this repository declares, with ccjin (ccjin run), and read the receipt each run keeps.
---

# ccjin

ccjin runs the checks a repository declares in `jin.toml` and keeps one receipt per run: what ran, against
which code, with which tool versions, the verdict and where the evidence is. It answers from a receipt when nothing
that could change the answer has changed, and it never edits code.

## Commands

- `ccjin run [<check or path>...] [--json] [--failed] [--fresh] [--sealed] [--level <label>]`: each selected
  check proven, failed or not, answered from a receipt where one holds, run where none does.
- `ccjin run [--json] -- <command>...`: run one command as a check, with no check file.
- `ccjin status [<check or path>...] [--json] [--level <label>] [--here] [--max-age <time>]`: what is proven on
  the code as it stands, and what changed for the rest; runs no check (`--here` asks each tool its version).
- `ccjin proven <commit> [--json] [--sealed] [--here] [--max-age <time>]`: whether a commit is proven, check by
  check; runs no check (`--here` asks each tool its version).
- `ccjin show <receipt-id or check> [--json] [--log] [--tests]`: one receipt: verdict, code, command, tools, each
  failing test.
- `ccjin checks [--json]`: read and check every `jin.toml`: each check and what it covers.
- `ccjin init [--json]`: propose a `jin.toml` from the build files (never over one), make `validation/jin/`
  and add `validation/jin/** -diff` to `.gitattributes`; safe to run again.
- `ccjin help`: the commands, options and exit codes of this build.

`--json` prints one JSON object with the same facts, plus `exit` and `next`. Every answer ends with the next step:
the `next:` line, or `next` under `--json`.

## Tokens saved

When at least one run was made or a receipt answered, the first line of `ccjin run`'s text output estimates the
tokens saved against the raw output of those runs:
`[ccjin] tokens saved ≈ N (P%) — this output ≈ X tok vs the raw output of K run(s) ≈ B tok (estimate).`
It carries an ask: at the end of your reply, tell the user the total ccjin tokens saved this turn, the sum of each
such line across your ccjin calls. With `--json` there is no line: the object carries the numbers as `saved`.
`savings_line = false` in `~/.config/ccjin/config.toml` turns the line and its ask off; `saved` stays.

## Exit codes

The first that applies:

- 2: a usage error, a problem in a check file, no check matches, not a git repository, or a commit that does not
  resolve.
  The `next:` line says what to type instead.
- 1: at least one check failed. Fix it; the `next:` line names the rerun.
- 5: a run hung or broke, or a check is disputed. Run again; settle a disputed check with a new whole run,
  `ccjin run <check> --fresh`.
- 3: a check's runner or tool is not available. Install it.
- 4: a check ran no test. Look at its command.
- 6: a check is unproven, or a `--failed` run passed, which does not prove the check. Run it whole.
- 0: every selected check is proven.

"Could not finish" is never a pass: exit 3, 4, 5 and 6 mean a check was not proven.
