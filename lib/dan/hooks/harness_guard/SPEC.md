## SPEC

Shared shell helpers now live in `dan.hooks.words`, including `long_option.py`. The harness code lives in `dan.hooks.harness_guard`. The original entry specification follows.

```text
PreToolUse (global): a team session never changes the harness (Bob, 2026-10-30).

The harness is what runs the teams, not any team's product: codeteam itself, the agent catalog, each team's role
files, Claude home and v2 state, Claude Code's own settings, and herdr's config. Teams were spending their time
"fixing" it, and one session changed the global model for everything. This hook refuses a write there from any
session codeteam started (CODETEAM_MANIFEST set), except team-codeteam's, whose product the harness is.
Reads are fine unless a stdout redirect (the forms below, on a command that is not git's; git is judged by its own
outputs, below) sends their output anywhere, even outside the harness, and a harness path is among their words or
they run in a harness folder (Orc's ruling #10465).
Sessions outside codeteam (Bob's own) are never touched. An empty or blank worktree_root protects
~/devlop/team-<stem>/team/... as an absent one does; a relative root is resolved against the
symlink-resolved manifest's directory. A root that cannot be resolved supplies no team root. When the manifest is
unreadable, there is no team root, so `team/roles`, `team/claude`, `team/v2`, `team/launch`, `team/HALTED` and
`team/team.json` are not harness roots and nothing refuses the orchestrator's writes there; lanes remain inside their walls.

Covers Edit, Write, MultiEdit and NotebookEdit by path, and Bash commands that write into the harness: a redirect, or
a git archive's -o/--output, to a harness file; tee, cp, mv, rm, ln and the like, or sed or perl editing in place (-i, -Ei, -pi.bak, --in-place: edit_script.py, which also tells the
script from the files), among a part's words, except a part whose program only reads (read_only_program.py: grep, rg, cat...) and that no here-document feeds, naming a harness path (a relative one resolved where the command runs); a git commit/add/push/checkout/reset... run in a harness folder or given one as its
--git-dir, --work-tree, GIT_DIR, GIT_WORK_TREE or core.worktree (from `-c`, or `--config-env` naming a variable the
command assigns; one naming any other variable is refused, its value unknown; a relative core.worktree taken from the
git directory, as git does: the --git-dir or GIT_DIR value, or the one git discovers walking up from where it runs),
whatever global options (-c, --namespace, --no-pager...) come before the verb; a one-target ln run in a harness
folder; a tar extracting into a harness folder (its -C / --directory, else where it runs; not with -O); sudoedit or
`sudo -e` of a harness file; and any part but git's with a stdout redirect (`>`, `1>`, `>>`, `&>`, `&>>`, `>|`, glued or
standalone; not `2>` or a descriptor move such as `>&2`), which makes the whole part a write: a harness path among its
words, or a harness folder it runs in (unzip, curl -o); not an echo or printf (echo_only.py): it is no write verb and runs no
folder's write, so its words are placed where it runs (one may reach a shell through a pipe), never refused for
being unknown themselves; in a folder the guard cannot know only its absolute and `~` paths are placed, which placed()
refuses there as it refuses any word. VAR=value prefixes and wrappers (env, nohup, timeout, nice,
noglob, `!`, sudo...) are dropped first, through strip_prefix.py, the one wrapper list: an `env -C D`
(or `sudo -D D`) runs the command in D, and a line `env -S` or `sudo -s` hands on is judged as a command of its own.
Each word is expanded first ($NAME and ${NAME}, shell_value.py) from the names set before it on the command line, else
the hook's environment: an `export` (or `declare -x`, `typeset -x`) NAME=VALUE, or a part made only of NAME=VALUE
words, gives NAME, its value expanded as it is recorded (in a part of NAME=VALUE words alone each value also sees
those before it, as both shells assign such a part left to right), to the parts after it, under their own prefixes.
A `for NAME in WORDS` header gives the parts after it NAME, once per value of WORDS expanded the same way
(loop_readings.py), until an assignment or export of NAME. The command is read with its quoted and backslash-escaped
`{`, `}`, `,`, `*`, `?`, `[`, `]`, `~`, `$` and backtick protected as stand-ins (quoted_literal.py, stand_ins.py), so
they are literal text to every step below (literal_text.py and resolve.py turn them back); a line handed on (`env -S`,
`sudo -s`, `sh -c`, a runner such as xargs) reads its `$` and backtick real, since the shell it goes to expands
them, and is read from the words' real characters too (line_literal.py). Each outermost command
substitution (`$( )` or backticks) is masked out of the line first (masked_substitutions.py), so a word holding one is
unknown, and its inner command is judged as a command of its own under every folder and variables a part of the line was
judged with (bash_target.py, inner_target.py), refused when that takes more than 256 inner judgements; a line handed
on has its substitutions masked and judged the same way, under the folders its parts run in (line_target.py). A quoted
here-document's body is dropped as text when it feeds a cat whose output goes to no command (no substitution around
it, no pipe or process substitution after it in its pipeline, or after a group holding it: feeds_cat.py); for any other command it stays as words of its part, its quotes, backslashes and
`;&|<>` made spaces, so a write verb and a path in an interpreter's code (`python3 - <<'EOF'`) are judged as words. Two
gaps stay open: a shell reading it (`bash <<'EOF'`) is not judged as a command line, and a `$HOME` or other expansion in
the body is protected (literal), so a shell the interpreter runs expands what the guard did not. A variable's value gives back its `*`, `?` and `[ ]` as a pattern
however it was quoted (unquoted_value.py).
A command's VAR=value prefixes are read two ways, and a write either reading lands in the harness is refused: in
turn, each value seeing those before it (zsh; bash when the name is already exported), and at once, each seeing only
the names set before the command (bash when the name is a plain shell variable: `H=/outer; H=/x V=$H/dd cmd` gives
V=/outer/dd), since the guard does not know which names are exported. That covers an env -C
folder, the git trees and -C folders below, and a `cd $NAME`. Each word after a command's prefixes is first replaced
by the words its braces expand to (`{a,b}`, `{1..3}`; brace_words.py), as the shells do before expanding variables,
so `touch {X,Y}` writes both X and Y; a word holding a real (unquoted) *, ? or [ is then read as the files it matches in the folder the
part runs in (glob_matches.py), each judged, and as written when it matches none; a `**` reads zsh's way (any depth,
no symlinked folder followed, plus the folder itself when a trailing `**/` matches zero folders, which can only refuse
more), and one that matches more than glob_matches' cap of 1000 files, or walks more than
its 10000 folders, cannot be known; nor
can one whose braces give too many words, nor a word still
holding `$` or a backtick after that, even where a `..` after it would normalise it away: a redirect's file, a write
verb's word (tee, cp, touch...), a tar's -C folder or a git archive's output that cannot be known refuses the write
wherever the part runs; a part run in such a folder (after `cd $UNSET` or a cd given several dirs or dirs whose braces
give more than one word, until a cd to an absolute or ~ folder, or a bare cd home; an unknown env -C or git -C) has
every write the guard reads refused, and a git write given such a tree or git directory is refused; a part that writes
nothing (`echo $UNSET`, redirected or not, apart from the redirect's own file) is allowed. Such a refusal names the word the guard cannot read and the Edit tool as the way to make the change.
A write runs in its git command's `-C <dir>` when
given, else in the folder folder_step follows the command's `cd`s to (each cd taken to succeed; one in a pipeline,
a background list or after `cd X ||` (`! cd X &&` when negated) moves nothing, and only assignments, `command`,
`time`, `builtin`, `noglob`, `nocorrect` and `!` may come before a cd it follows, each running cd in the shell
itself: `env cd X` and `nohup cd X` run cd as a program, which moves nothing), else in the session's cwd. A redirect's
write target is checked in every part, one running codeteam's own tools included, whose other words are never read as
writes; git is judged by its own outputs.

Its helpers live beside this hook, one per file: segments.py (the command's parts; an `&` or `|` of a redirect
operator such as `2>&1` does not split), with command_newlines.py (the newlines that end a command) and
shell_text.py (the command's code, its quoted strings, comments and here-document bodies blanked) under it,
redirects.py (a part's words apart from its redirects, and the files those write),
command_words.py (a part's words from its program, with its assignments, env -C folder and env -S / sudo -s
lines, through strip_prefix.py), folder_step.py and folder_state.py (the folder a part runs in), part_folders.py, real_path.py (a resolved path),
git_globals.py (git's global options and the part's GIT_DIR, GIT_WORK_TREE and --config-env variables: its -C
values, the trees it works on, where its verb sits, the relative core.worktree values given without a git
directory, which harness_guard/discovered_git_dir.py places, and the --config-env worktrees and trees it cannot
know),
git_folder.py, archive_outputs.py (a git archive's output files), brace_words.py (the words a word's braces expand
to), glob_matches.py (the paths a word's pattern matches in a folder), tar_targets.py (the folders a tar extracts
into, its long options read through zone_guard/long_option.py) and shell_value.py (a word with its variables expanded,
or None when it cannot be known). The helpers import nothing from harness_guard/, so
part_folders and folder_step take its HOME folder, and part_folders, folder_step, git_folder and tar_targets take its cwd resolver, as
arguments.
Its own code is in harness_guard/ beside it, one public symbol per file, private helpers beside it; each setting sits in config.py or beside the code that reads it.
Among them: quoted_literal.py (the command with its literal characters protected), stand_ins.py (the stand-in for each),
literal_text.py (stand-ins turned back), unquoted_value.py, loop_readings.py (a `for` header's bindings), edit_script.py
(sed's and perl's script words and in-place options), echo_only.py (an echo or printf part),
whose text is data when stdout goes to a file outside /dev/ and /proc/, is not moved to a
descriptor, and no pipe follows the part. The file is still judged; text that can reach a
pipe is still placed, since it may be a shell script. read_only_program.py (a part whose program only reads), command_start.py (where a
part's command word is, after leading shell keywords) and git_writes.py (a part's git writes and their trees).
```
