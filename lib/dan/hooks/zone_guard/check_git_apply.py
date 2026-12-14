from functools import partial
import os
import re

from dan.hooks.zone_guard.as_file import as_file
from dan.hooks.zone_guard.check_write import check_write
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.git_diff_names import git_diff_names
from dan.hooks.zone_guard.refuse_nul_names import refuse_nul_names
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.stdin_file import PIPED

# git's global options that take the next word as their value (git.c); `--opt=value` is one word.
_TAKES_VALUE = ("-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env", "--attr-source")


def _git_folder(ctx, args, cwd):
    """The folder git runs in after the global options at the head of `args`, run from `cwd`: each -C DIR is read
    from the folder before it, and one holding `$`, or relative to an unknown folder, makes it unknown (None). Also
    the index of the subcommand (len(args) when there is none) and the last -C value holding `$` ("" when none)."""
    folder, i, hidden = cwd, 0, ""
    while i < len(args) and args[i].startswith("-"):
        if args[i] == "-C" and i + 1 < len(args):
            d = args[i + 1]
            hidden = d if "$" in d else hidden
            known = "$" not in d and (folder is not None or os.path.isabs(ctx.expand(d)))
            folder = resolve(ctx, d, folder) if known else None
        i += 2 if args[i] in _TAKES_VALUE else 1
    return folder, i, hidden


def _apply_args(args):
    """git apply's arguments `args` read: its patch files (every non-option word, every word after "--", and "-"),
    its -p value (the last; None when there is none) and its --directory root ("" when there is none)."""
    files, p, root, i = [], None, "", 0
    while i < len(args):
        w = args[i]
        i += 1
        if w == "--":
            files += args[i:]
            break
        if w == "-p" and i < len(args):
            p, i = args[i], i + 1
        elif w == "--directory" and i < len(args):
            root, i = args[i], i + 1
        elif w.startswith("-p") and len(w) > 2:
            p = w[2:]
        elif w.startswith("--directory="):
            root = w[len("--directory="):]
        elif w == "-" or not w.startswith("-"):
            files.append(w)
    return files, p, root


def _strip(p, strict):
    """The strip count git apply takes from the -p value `p`, read as git's atoi does (the leading number, else 0;
    a negative one is taken as 0); 1 with no -p. A value holding `$` or a backtick is refused: git would take a
    number the guard cannot know, which decides every name it writes."""
    if p is None:
        return 1
    if "$" in p or "`" in p:
        if strict:
            deny(f"git apply -p `{p}`: a strip count the guard cannot know")
        return None
    m = re.match(r"\s*([+-]?\d+)", p)
    return max(int(m.group(1)), 0) if m else 0


def _known(path, folder):
    return not any(c in path for c in "\0$`") and (folder is not None or os.path.isabs(path))


def _sources(ctx, paths, folder, stdin, read_stdin, strict):
    sources = [resolve(ctx, f, folder) for f in paths if strict or _known(f, folder)]
    if read_stdin:
        if strict and stdin is PIPED:
            deny("git apply reading a pipe the guard cannot read: use git apply FILE")
        sources.append(stdin)
    return sources


def _writes(ctx, files, folder, stdin, root, strip, strict):
    paths = [f for f in files if f != "-"]
    sources = _sources(ctx, paths, folder, stdin, not paths or "-" in files, strict)
    found = [git_diff_names(ctx, s, strip) if s else None for s in sources]
    if strict:
        refuse_nul_names("git apply", sources, found)
    unread = any(names is None and (s is not None or not paths) for s, names in zip(sources, found))
    writes = [as_file(os.path.join(root, n)) for names in found if names for n in names]
    if unread:
        writes.append(as_file(root or "."))
    return writes


def _targets(writes, folder, strict):
    if not strict:
        return [w for w in writes if _known(w, folder)]
    hidden = next((w for w in writes if "$" in w or "`" in w), None)
    if hidden is not None:
        deny(f"git apply writing `{hidden}`: a name holding `$` or a backtick, which git takes as written")
    return writes


def check_git_apply(ctx, args, cwd, stdin=None, process=False, *, judge=None, strict: bool = True):
    """Pass to `judge` (default check_write) each file `git apply` writes or deletes when `args` (run from
    `cwd`, `stdin` its stdin as stdin_file gives it) runs apply; any other subcommand is left to check_git. git runs
    in the folder its -C options give (_git_folder). A process substitution in its segment (`process`) hides what it
    reads and is refused. So is a git folder the guard cannot know (a -C value holding `$`, or `cwd` None), as
    check_patch refuses patch's: every patch it reads, from a file or stdin, can name any file there. apply reads each
    patch file, resolved from the git folder, and stdin when there is none or one is "-"; a stdin that is stdin_file's
    PIPED (a pipe from anything but `cat FILE...`) is refused, since git would write what the guard cannot read. Each
    name git_diff_names reads from them under -p (_strip) is joined under the --directory root and judged from the
    git folder; a name holding `$` or a backtick is refused, since git takes a name as written (the judge receives
    `literal=True`) and the guard will not read it as a shell word. A source giving a name that
    holds a NUL byte (raw or quoted) is refused, naming the source. When a source cannot be read (stdin_file's
    UNREAD, a missing file, or stdin None with no patch file), the git folder joined with the root is judged, after
    the names, as check_patch judges patch's."""
    if judge is None:
        judge = partial(check_write, ctx)
    folder, i, hidden_c = _git_folder(ctx, args, cwd)
    if i >= len(args) or args[i] != "apply":
        return
    if strict and process:
        deny("git apply with a process substitution: the guard cannot see what it reads or writes")
    if strict and folder is None:
        deny("git apply in an unknown folder" + (f" `{hidden_c}`" if hidden_c else ""))
    files, p, root = _apply_args(args[i + 1:])
    strip = _strip(p, strict)
    if strip is None:
        return
    writes = _writes(ctx, files, folder, stdin, root, strip, strict)
    for w in _targets(writes, folder, strict):
        judge(w, folder, "git apply", literal=True)
