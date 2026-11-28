# Additions to codeteam-jj from the Gortex review (2026-11-28)

**Source.** Bob, through Bob-chat-session #20378: "Don't defer the action ... send the program's their updated
missions." The mission text is the "Dan (codeteam-jj)" and "Every tool: the tokens-saved line" sections of
`~/dev_docs/forge-design/gortex-review/MISSIONS-from-gortex-2026-11-28.md`. Gortex is github.com/zzet/gortex
(Apache-2.0), checked out at `~/devlop/3rdParty/gortex` (commit 69d71d8); every reference below is into that checkout.
We rebuild each design in our own code. Nothing is copied.

**Place in the plan.** These items are additions, not a new order of work, and the milestone order is unchanged.
- Item 1 rides milestone 6 (teams use Tessera, Code Chi Ting, as their code index), because it points agents at Ting.
  It is built on a team when milestone 6 starts there.
- Items 2, 3 and 4 are milestone 17. It starts now, beside the current milestone, and does not change it: in each
  lane's queue, milestone 12's orders go first.

## 1. A nudge from Read and Grep toward Ting
- **What it does.** A PreToolUse hook on `Read`, `Grep` and `Glob` runs in the sessions of a team whose code index is
  Ting. It counts the session's run of such calls on files Ting indexes. At the third call in a row, it answers once
  with a soft deny. The deny names the Ting call that answers the same need: one symbol's source, a context pack, or a
  search. The count then starts again, so the next call goes through. Any Ting call also resets the count.
- **Limits.** The hook never refuses two calls in a row. It never nudges on a file Ting does not index (docs, config,
  prose). When Ting cannot be reached, it does nothing. (Gortex: `internal/hooks/pretooluse.go` `adaptiveNudge`,
  `nudgeThreshold = 3`, :464-500.)
- **Not chosen.** Gortex's block on whole-file reads of indexed files: that is a refusal, and Bob asked for a nudge.
- **The shell-search hook.** The codegraph-first hook that stops a shell `rg` or `grep` for a code symbol stays as it
  is. Pointing it at Ting is part of milestone 6's agent-text work.
- **Done when:**
  - hook tests show that the third call in a row is nudged and the fourth goes through, that a Ting call resets the
    count, and that a call on a file Ting does not index is never nudged;
  - on the first milestone-6 team, the installed hooks include this one.

## 2. The charter shown again after compaction (charter Dan, "What it does" 5)
- **What it does.** When the designer's or the orchestrator's session starts again after a compaction (SessionStart
  with source `compact`), a hook adds the product's charter to the session's context. It uses SessionStart because
  Claude Code discards PreCompact output (Gortex `docs/onboarding.md`:150).
- **The charter's path.** The path is a setup value in the team's manifest, and so creator's. A team with no charter
  path gets nothing and no error. Other seats, and a session's first start, get nothing.
- **Files a hook reports as changed.** Where a hook reports a session's changed files, it names only the files that
  session wrote. A PreToolUse record of each Edit or Write target gives that list. Files it cannot attribute are
  listed apart, under their own heading, not dropped (Gortex `docs/onboarding.md`:151, `docs/features.md`:143).
- **Done when:**
  - hook tests show that a compact start shows the charter to the designer and to the orchestrator;
  - the same tests show that a first start and every other seat get nothing, and that a team with no charter path
    gets nothing and no error;
  - one codeteam-jj designer compaction shows the charter.

## 3. A process is stopped only after its identity is checked
- **What it does.** Every place the loop or the landing tools end a process records the process's identity when it
  starts it, beside the PID: the PID, the process's own start time as the operating system reports it (its birth
  token), and the lock it holds, if any. This covers the loop's kills of a session or runner, a session's idle exit,
  and a runner's restart.
- **The check before a signal.** Before sending a signal, the tool reads the PID's start time again and checks the
  lock. It signals only when both still match.
- **When the check fails.** A mismatch, a missing token or a lock now held by someone else sends no signal. The tool
  writes `unknown owner: <pid>` in its record, and leaves the process alone. It never stops a process on its PID
  alone, because a stale PID may belong to another process by then (Gortex `docs/daemon-shutdown.md`:65-67).
- **Done when:** tests show that a PID reused by another process, so that the start time differs, is not signalled;
  that a matching process is signalled; and that a record with no birth token is refused, with `unknown owner` in the
  record.

## 4. Tokens saved: agent sessions only
- **The writers' rule.** Each tool keeps this rule (Gortex `internal/mcp/savings_retrieval.go`, `docs/savings.md`):
  - a file's baseline is credited once per session;
  - at most 8 files count per call;
  - the baseline is the files the agent would have read without the tool, not the whole repository;
  - no line is written when no agent session called, that is when `CODETEAM_SESSION` is unset.
- **The new key.** A savings line gains the key `session`: the `CODETEAM_SESSION` value of the session that called
  (SPEC-deck-savings, Source).
- **The deck's total.** The deck totals only lines whose `session` is a non-empty string, and skips every other line.
  Lines written before the tools adopted the rule are therefore left out. That is the point: they were counted
  without it.
- **Done when:**
  - deck tests show that a line with no `session` key, or with an empty one, is skipped;
  - the panel's total, on a sample of real lines, counts only lines with a session;
  - Orc-Codeteam-jj has sent the key and the writers' rule to the orchestrators of the tools that write savings lines
    (ts, cctao, mr/ccwuji), as #6602 sent the line shape.

## Waiting on Bob, not in this file
Edit by symbol (`edit_symbol`, `batch_edit`) is the missions file's open question, about Ting's charter. It is not
codeteam-jj's to build.
