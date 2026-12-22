from functools import partial
import os
import re

from dan.hooks.zone_guard.as_file import as_file
from dan.hooks.zone_guard.check_write import check_write
from dan.hooks.zone_guard.diff_folder_strict import diff_folder_strict
from dan.hooks.words.deny import deny
from dan.hooks.words.git_globals import git_globals
from dan.hooks.words.git_options import git_options
from dan.hooks.zone_guard.git_apply_args import git_apply_args
from dan.hooks.zone_guard.git_diff_names import git_diff_names
from dan.hooks.zone_guard.glued_tilde import glued_tilde
from dan.hooks.zone_guard.refuse_nul_names import refuse_nul_names
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.stdin_file import PIPED
from dan.hooks.zone_guard.unplaced_word import unplaced_word
from dan.hooks.zone_guard.unread_diff_refused import unread_diff_refused


def _place(ctx, path, folder):
    if unplaced_word(path) or (folder is None and not os.path.isabs(ctx.expand(path))):
        return None
    return resolve(ctx, path, folder)


def _git_folder(ctx, args, cwd, envs):
    """The folder git runs in after the global options in `args` from `cwd` under the prefix `envs` (git_globals),
    each -C read from the one before, None once one is unplaced_word or relative to an unknown folder; the index of
    the subcommand; the last unplaced -C value (""); the trees git works on, placed from that folder (None when
    unknown); and those of them that are work trees, not git dirs. Glued values are read as glued_tilde does."""
    envs = envs or {}
    glued = [_glued(w) if w.startswith("--") else w for w in args]
    chdirs, trees, i, discovered, blind = git_globals(["git", *glued], envs)
    folder, hidden = cwd, ""
    for d in chdirs:
        hidden = d if unplaced_word(d) else hidden
        folder = _place(ctx, d, folder)
    work = list(trees)
    dirs = [envs["GIT_DIR"]] if "GIT_DIR" in envs else []
    for d in dirs + [value for option, value in git_options(["git", *glued])[0] if option == "--git-dir"]:
        if d in work:
            work.remove(d)
    placed = [_place(ctx, t, folder) for t in trees] + [None for _ in (*discovered, *blind)]
    return folder, i - 1, hidden, placed, [_place(ctx, t, folder) for t in work]


def _glued(word):
    name, eq, value = word.partition("=")
    return f"{name}={glued_tilde(value)}" if eq else word


def _folders(ctx, bases, root):
    if not root:
        return bases
    return [*bases, *(_place(ctx, root, base) for base in bases)]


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


def _sources(ctx, paths, folder, stdin, read_stdin, strict, guarded):
    sources = [resolve(ctx, f, folder) for f in paths if strict or guarded or _known(f, folder)]
    if read_stdin:
        if guarded and stdin is PIPED:
            deny("git apply reading a pipe the guard cannot read: use git apply FILE")
        sources.append(stdin)
    return sources


def _writes(ctx, files, folder, stdin, root, strip, strict, guarded):
    paths = [f for f in files if f != "-"]
    sources = _sources(ctx, paths, folder, stdin, not paths or "-" in files, strict, guarded)
    found = [git_diff_names(ctx, s, strip) if s else None for s in sources]
    if strict:
        refuse_nul_names("git apply", sources, found)
    unread = any(names is None and (s is not None or not paths) for s, names in zip(sources, found))
    writes = [as_file(os.path.join(root, n)) for names in found if names for n in names]
    if unread:
        if guarded:
            deny("git apply: the guard cannot read the diff; use git apply FILE; only the designer is exempt from "
                 "diff inspection")
        writes.append(as_file(root or "."))
    return writes


def _targets(writes, folder, strict):
    if not strict:
        return [w for w in writes if _known(w, folder)]
    hidden = next((w for w in writes if "$" in w or "`" in w), None)
    if hidden is not None:
        deny(f"git apply writing `{hidden}`: a name holding `$` or a backtick, which git takes as written")
    return writes


def check_git_apply(ctx, args, cwd, stdin=None, process=False, *, judge=None, strict: bool = True,
                    envs=None) -> None:
    """Judge git apply targets under the folder git runs in and under each work tree."""
    if judge is None:
        judge = partial(check_write, ctx)
    folder, i, hidden_c, trees, work = _git_folder(ctx, args, cwd, envs)
    if i >= len(args) or args[i] != "apply":
        return
    files, p, root = git_apply_args(args[i + 1:])
    targets = _folders(ctx, [folder, *trees], root)
    guarded = unread_diff_refused(ctx)
    strict = strict or (guarded and diff_folder_strict(ctx, targets))
    if guarded and process:
        deny("git apply with a process substitution: the guard cannot see what it reads or writes")
    if strict and None in targets:
        hidden = hidden_c or (root if unplaced_word(root) else "")
        deny("git apply in an unknown folder" + (f" `{hidden}`" if hidden else ""))
    strip = _strip(p, strict)
    if strip is None and not guarded:
        return
    writes = _writes(ctx, files, folder, stdin, root, strip or 0, strict, guarded)
    if strip is None:
        return
    for base in [folder, *(t for t in work if t is not None)]:
        for w in _targets(writes, base, strict):
            judge(w, base, "git apply", literal=True)
