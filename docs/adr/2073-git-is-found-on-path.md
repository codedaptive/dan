# 2073. git is found on PATH

- Date: 2026-12-28
- Decided by: Orc-Dan2x (#17302, corrected #17311), confirmed by Designer-Dan2x

## What changed in the spec

`zone/docs/SPEC.md`: `dan.paths.wuji.GIT` is `"git"`, found on `PATH` by the process, not
`"/opt/homebrew/bin/git"`. A missing git gives `"git not found"`.

## Why

The fixed path exists only on a Mac with Homebrew, so landing could not run on Windows or Linux, and one landing ran
two git builds: Dan's fixed one and the bare `git` landing already used. A bare name gives one git on every platform.
`GitAdapter` keeps its refusal when no git is found.
