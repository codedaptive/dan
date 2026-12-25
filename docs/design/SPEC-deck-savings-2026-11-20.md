# Deck: the tokens-saved panel (addendum to SPEC-deck-2026-11-02)

Designer-CodeteamJJ, 2026-11-20, for milestone codeteam-jj 8 (Bob, 2026-11-20, creator RULING #6583; Orc-Codeteam-jj
#6585). SPEC-deck-2026-11-02.md and SPEC-deck-look-2026-11-04.md stay where Bob's specs live
(team-codeteam/design/Designer-Codeteam/specs/). This file adds only what the ruling needs. Where SPEC-deck-look's
"Not in this version" section and this file differ, this file wins for this panel: the ruling is newer. The same
holds for SPEC-deck-look's left-column row (:48), which ends "then one `halted` box": the column goes on with the
milestones panel (SPEC-deck-milestones-2026-11-19.md), then this one, so it ends halted, milestones, tokens saved.

The deck runs no `du` (creator #17656, 2026-11-25): the web deck's repeated scans loaded the machine and gave
wrong sizes, since `du` does not see the space macOS frees on demand. Two items of SPEC-deck-look change:
- Item 8 (:123-126) becomes **DISK**: the volume's free space (`codeteam_disk_free`), one body row. There are no
  per-team bars, worktree or build-folder sizes, scan age or salmon worktree.
- `d disk now` leaves item 10's key line (:128).

The deck covers every team whose manifest it finds, not only `teams/*.toml` (SPEC-deck :18; deck #18037).
For each `~/devlop/team-<x>` it takes the first of `team-<x>/team/manifest/<x>.toml`, `teams/<x>.toml` in the
checkout, and `team-<x>/design/*/teams/<x>.toml`, the same order as the build-queue watchdog.

## The ruling
"ts, tm and mr are each getting a graft-style tokens-saved line in the agent's context, with an off switch in the
tool's user configuration. Each also appends one line per answer to ~/.local/state/<tool>/savings.jsonl (time,
folder, verb, output and baseline tokens). Your part, as one small milestone: a deck panel that totals it per team
and per day, labelled as an upper bound. Leave the line on in every team's sessions (the default)." (#6583)

## Source
- The deck reads `~/.local/state/tessera/savings.jsonl`, `~/.local/state/cctao/savings.jsonl` and
  `$XDG_STATE_HOME/ccwuji/savings.jsonl`, the files of ts, cctao and ccwuji, and labels each tool by its command (ts,
  cctao, ccwuji). The ruling's second tool is Code Chi Tao, `cctao`, since the Tao rename (SPEC-rename, "The state and
  config folders"). Its third is Code Chi Wuji, `ccwuji`, since mr's rename (Wuji ADR 0027; PLAN-finish-wuji step 5).
  The deck reads no folder under an old name: not `~/.local/state/mortar/`, whose lines Wuji neither reads nor moves.
  A missing file counts as no lines.
- The first two are the paths the ruling names, under `~/.local/state`, not `$XDG_STATE_HOME`. If those tools ever
  write under `$XDG_STATE_HOME`, this file and the deck change together.
- ccwuji writes under `$XDG_STATE_HOME` (Wuji SPEC-cli 01, "The tokens-saved record"). The deck finds its folder as
  Wuji does: when `XDG_STATE_HOME` is unset, empty or not an absolute path, the folder is `~/.local/state/ccwuji/`.
- Each line is one JSON object for one answer, in this shape, which the three tools' writers are to use
  (Orc-Codeteam-jj #6602 sent it to their orchestrators; no writer was built when this was written):

  | Key | Value |
  |---|---|
  | `time` | when the answer was given, RFC 3339 in UTC (`2026-11-20T07:46:00Z`) |
  | `folder` | the absolute path of the folder the tool answered in |
  | `verb` | the tool's verb for the answer |
  | `output_tokens` | the answer's tokens, an integer |
  | `baseline_tokens` | the tool's estimate of what the answer would have cost without it, an integer |
  | `session` | the `CODETEAM_SESSION` value of the agent session that called, a non-empty string |

- The writers count as SPEC-gortex-additions-2026-11-28 item 4 says: a file once per session, at most 8 files a call,
  and no line when `CODETEAM_SESSION` is unset (Bob via Bob-chat-session #20378).
- The deck reads `time`, `folder`, `output_tokens`, `baseline_tokens` and `session`. A line it cannot read, that lacks
  one of those five, whose `time` or token values are not of the shape above, whose `folder` is not a string holding
  an absolute path, or whose `session` is not a non-empty string, is skipped; so lines written before the writers
  took the rule are left out of every total. Other keys are ignored. "An integer" is a whole JSON number, so `1500.0` makes a line bad;
  "in UTC" is an offset of zero, written `Z` or `+00:00`.
- A line's saving is its baseline tokens less its output tokens, as written: the deck adds no estimate of its own and
  does not clamp a negative saving to zero.
- The deck never writes, truncates or locks these files.

## Team
- A line belongs to the team whose manifest's `worktree_root`, with `~` expanded, is the line's folder or a folder
  above it, compared by whole path parts: `~/devlop/team-codeteam` does not hold `~/devlop/team-codeteam-jj/x`.
- Paths are compared as written, after `~` is expanded and `.` and `..` parts are resolved by their text; symlinks are
  not followed, and the deck does not look at the file system to place a line.
- When more than one root holds a folder, the deepest root (the one with the most path parts) wins. When two
  manifests give the same root, the line belongs to the team whose manifest file name sorts first.
- A folder under no team's `worktree_root` belongs to `other`.
- A manifest with no `worktree_root` has the team folder `team-contract.md` gives, `~/devlop/team-<manifest stem>`
  (ADR 2041).
- The teams are the manifests the deck already reads. A manifest the deck cannot load is left out, so lines under its
  root belong to the next team whose root holds them, else to `other` (`savings_teams.py`).

## Day
- A line's day is the date of its time in the deck machine's local time zone. A line whose time has no local date
  (out of the platform's range) is skipped (`savings_by_day.py` `_local_day`).

## Where it shows
- One box titled `tokens saved (upper bound)`, in terminal and web, in the deck's left column after the milestones
  panel.
- For today and each of the six days before it, newest first: the day, then one row per team with any line that day
  (`other` last), showing the team's total for the day and the total for each tool.
- With no line in those seven days, the box is absent.
- "Upper bound" is in the title because the baseline is the tool's own estimate of what the answer would have cost
  without it, and an agent without the tool might not have spent all of it.

## Not in this panel
- Turning the tools' line off: it stays on in every team's sessions (#6583). Nothing in a team's manifest or session
  setup sets the tools' off switch.
