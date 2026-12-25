import shlex

from dan.hooks.words.git_top import git_top
from dan.hooks.zone_guard.run_option_values import run_option_values
from dan.hooks.zone_guard.zone_ref_for_each_repo import zone_ref_for_each_repo

# The git subcommands with an option whose value is a command line git runs (git 2.56's docs, `git <sub> -h`), as
# run_option_values reads them: (the run short letters, the run long names, the other short letters that take a
# value, the short letters whose optional value is attached only, the other long names that take the next word).
# The transport programs (fetch, pull, clone and ls-remote's upload-pack, push and send-pack's receive-pack) run
# through the shell for a local or ssh remote, archive --exec with --remote. ls-remote's --exec is its hidden
# spelling of --upload-pack.
_OPTIONS = {
    "rebase": ("x", ("--exec",), "sXC", "S", "--onto --strategy --strategy-option --whitespace --trailer --empty"),
    "difftool": ("x", ("--extcmd",), "t", "", "--tool"),
    "archive": ("", ("--exec",), "o", "", "--output --remote --format --prefix --add-file --add-virtual-file --mtime"),
    "grep": ("O", ("--open-files-in-pager",), "ABCefm", "O",
             "--max-depth --context --after-context --before-context --max-count --threads"),
    "fetch": ("", ("--upload-pack",), "jo", "", "--jobs --depth --refmap --server-option --filter"),
    "pull": ("", ("--upload-pack",), "sXo", "", "--strategy --strategy-option --cleanup --depth --refmap"),
    "clone": ("u", ("--upload-pack",), "obcj", "", """--origin --branch --config --reference --reference-if-able
        --template --depth --shallow-since --shallow-exclude --separate-git-dir --server-option --filter --revision
        --jobs --bundle-uri --ref-format"""),
    "ls-remote": ("", ("--upload-pack", "--exec"), "o", "", "--server-option --sort"),
    "push": ("", ("--receive-pack", "--exec"), "o", "", "--repo --recurse-submodules --push-option"),
    "send-pack": ("", ("--receive-pack", "--exec"), "", "", "--remote --push-option"),
    "send-email": ("", ("--to-cmd", "--cc-cmd", "--header-cmd", "--sendmail-cmd"), "", "",
                   "--to --cc --bcc --from --reply-to --in-reply-to --subject --smtp-server-port --identity"),
    "instaweb": ("d", ("--httpd",), "mpb", "", "--module-path --port --browser"),
    "web--browse": ("bt", ("--browser", "--tool"), "c", "", "--config"),
}
# The subcommands that run their line in the folder git was run in: grep (its pager), clone (run outside any
# repository) and the scripts git runs without going to the top. The others are judged at the repository top, the
# folder the guard assumes git runs them in.
_FROM_FOLDER = {"grep", "clone", "send-email", "instaweb", "web--browse"}
# send-email's --smtp-server runs the program its value names when that is a full path (`git send-email --help`).
_SMTP = ("", ("--smtp-server",), "", "", ())


def _table(sub):
    """_OPTIONS's entry for `sub` as run_option_values takes it, its valued long names split into a list."""
    *runs, valued_long = _OPTIONS[sub]
    return (*runs, valued_long.split())


def _send_email(rest):
    """The lines `git send-email` with the words `rest` runs: its *-cmd values and an --smtp-server that is a full
    path. Its option parser (Perl's Getopt::Long) reads a long option after one `-` too, so each such word is read
    as written with `--`."""
    words = [f"-{word}" if word.startswith("-") and not word.startswith("--") and len(word) > 2 else word
             for word in rest]
    found = run_option_values(words, _table("send-email"))
    return found + [shlex.quote(path) for path in run_option_values(words, _SMTP) if path.startswith("/")]


def _foreach(rest):
    """The command line `git submodule ... foreach ... <command>` (the words `rest` after `submodule`) runs, else
    None: past submodule's own options, `foreach`, then its options (--recursive, -q) and an optional `--`. One word
    goes to the shell as it is; several are run as those words."""
    words = list(rest)
    while words and words[0].startswith("-"):
        words.pop(0)
    if words[:1] != ["foreach"]:
        return None
    words.pop(0)
    while words and words[0].startswith("-"):
        if words.pop(0) == "--":
            break
    if not words:
        return None
    return words[0] if len(words) == 1 else shlex.join(words)


def zone_ref_runs(ctx, sub, rest, folder, aliases, envs):
    """Refuses (deny) the git subcommand `sub` with the words `rest`, run at `folder` (None when unknown), when a
    command line it runs from its own words is one the guard refuses: each such line is judged by the guard's own
    check_command, nested git included, at the folder git runs it in (the repository top, or `folder` for
    _FROM_FOLDER; one it cannot know, None, for submodule foreach, which runs in each submodule).
    The lines: the values _OPTIONS names (rebase -x, difftool -x, grep -O, archive --exec, the transport programs,
    send-email's *-cmd and a full-path --smtp-server (_send_email), instaweb --httpd, web--browse --browser),
    `git bisect run <cmd>...` (its words, quoted as git hands them to the shell) and `git submodule foreach`
    (_foreach). git for-each-repo's words are a git command judged by zone_ref_for_each_repo, with `aliases` and
    `envs` (the command's -c aliases and its VAR=value prefix). A core.sshCommand given on the command line is
    judged by check_git (refuse_ssh_command). Not seen: any other command git runs from config (core.pager, a
    core.sshCommand in a config file, diff.external, a difftool's or mergetool's cmd), from a script file the line
    names, or from rebase -i's todo list as edited. An upstream-prs fork commit or push separately refuses program keys
    such as core.sshCommand and diff.external from the command or the clone's local config."""
    if sub == "for-each-repo":
        zone_ref_for_each_repo(ctx, rest, aliases, envs)
        return
    check_command = ctx.check_command
    if sub == "submodule":
        line = _foreach(rest)
        if line is not None:
            check_command(ctx, line, None)
        return
    if sub == "bisect":
        lines = [shlex.join(rest[1:])] if rest[:1] == ["run"] and rest[1:] else []
    elif sub == "send-email":
        lines = _send_email(rest)
    elif sub in _OPTIONS:
        lines = run_option_values(rest, _table(sub))
    else:
        return
    here = folder if folder is None or sub in _FROM_FOLDER else git_top(ctx, str(folder))
    for line in lines:
        check_command(ctx, line, here)
