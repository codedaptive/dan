from functools import partial
import os
import re

from dan.hooks.zone_guard.apply_alias import apply_alias
from dan.hooks.zone_guard.as_file import as_file
from dan.hooks.zone_guard.check_write import check_write
from dan.hooks.zone_guard.diff_folder_strict import diff_folder_strict
from dan.hooks.words.deny import deny
from dan.hooks.words.git_globals import git_globals
from dan.hooks.words.git_options import git_options
from dan.hooks.words.git_top import git_top
from dan.hooks.words.glued_tilde import glued_tilde
from dan.hooks.zone_guard.git_diff_names import git_diff_names
from dan.hooks.zone_guard.patch_readings import patch_readings
from dan.hooks.zone_guard.refuse_nul_names import refuse_nul_names
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.stdin_file import PIPED
from dan.hooks.zone_guard.unplaced_word import unplaced_word
from dan.hooks.zone_guard.unread_diff_refused import unread_diff_refused

UNREAD_DIFF = ("git apply or git am: the guard cannot read the diff; use git apply FILE or git am FILE; only the "
               "designer is exempt from diff inspection")


def _place(ctx, path, folder):
    if unplaced_word(path) or (folder is None and not os.path.isabs(ctx.expand(path))):
        return None
    return resolve(ctx, path, folder)


def _tree_paths(words, envs, trees):
    literal = {k: glued_tilde(envs[k]) for k in ("GIT_DIR", "GIT_WORK_TREE") if envs.get(k, "").startswith("~")}
    if literal:
        other = git_globals(words, envs | literal)[1]
        trees = trees + [alternate for path, alternate in zip(trees, other) if path != alternate]
    dirs = [source["GIT_DIR"] for source in (envs, literal) if "GIT_DIR" in source]
    dirs += [value for option, value in git_options(words)[0] if option == "--git-dir"]
    work = list(trees)
    for d in dirs:
        work.remove(d)
    return trees, work


def _git_folder(ctx, args, cwd, envs):
    """Place git's trees after each -C, keeping work trees separate from git directories."""
    words = ["git", *(_glued(w) if w.startswith("--") else w for w in args)]
    chdirs, trees, i, discovered, blind = git_globals(words, envs)
    folder, hidden = cwd, ""
    for d in chdirs:
        hidden = d if unplaced_word(d) else hidden
        folder = _place(ctx, d, folder)
    trees, work = _tree_paths(words, envs, trees)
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
    """Read git's leading strip count, defaulting to one without -p."""
    if p is None:
        return 1
    if "$" in p or "`" in p:
        if strict:
            deny(f"git apply or git am -p `{p}`: a strip count the guard cannot know; use a literal strip count")
        return None
    m = re.match(r"\s*([+-]?\d+)", p)
    return max(int(m.group(1)), 0) if m else 0


def _known(path, folder):
    return not any(c in path for c in "\0$`") and (folder is not None or os.path.isabs(path))


def _sources(ctx, paths, folder, stdin, read_stdin, strict, guarded):
    sources = [resolve(ctx, f, folder) for f in paths if strict or guarded or _known(f, folder)]
    if read_stdin:
        if guarded and stdin is PIPED:
            deny("git apply or git am reading a pipe the guard cannot read: use git apply FILE or git am FILE")
        sources.append(stdin)
    return sources


def _writes(ctx, files, folder, stdin, root, strip, strict, guarded):
    paths = [f for f in files if f != "-"]
    sources = _sources(ctx, paths, folder, stdin, not paths or "-" in files, strict, guarded)
    found = [git_diff_names(ctx, s, strip) if s else None for s in sources]
    if strict or guarded:
        refuse_nul_names("git apply", sources, found)
    unread = any(names is None and (s is not None or not paths) for s, names in zip(sources, found))
    writes = [as_file(os.path.join(root, glued_tilde(n))) for names in found if names for n in names]
    if unread:
        if guarded:
            deny(UNREAD_DIFF)
        writes.append(as_file(root or "."))
    return writes


def _targets(writes, folder, strict, guarded):
    if strict or guarded:
        hidden = next((w for w in writes if "$" in w or "`" in w), None)
        if hidden is not None:
            deny(f"git apply or git am writing `{hidden}`: a name holding `$` or a backtick, which git takes as "
                 "written; "
                 "write the path out with no $ or backtick (for example src/a.py)")
    return writes if strict else [w for w in writes if _known(w, folder)]


def check_git_apply(ctx, args, cwd, stdin=None, process=False, *, judge=None, strict: bool = True,
                    envs=None, files_only: bool = False) -> None:
    """Judges what the git apply or git am in `args` writes; with files_only, only from the patch files it names."""
    for reading in patch_readings(ctx, args):
        _judge_git(ctx, reading, cwd, stdin, process, judge, strict, envs or {}, files_only)


def _judge_git(ctx, args, cwd, stdin, process, judge, strict, envs, files_only):
    folder, i, hidden_c, trees, work = _git_folder(ctx, args, cwd, envs)
    parsed = apply_alias(ctx, args, i, envs, folder, reads_stdin=stdin is not None)
    if parsed is None:
        return
    sub, files, p, root = parsed
    if files_only and not (files := [f for f in files if f != "-"]):
        return
    from_top = sub == "am" and folder is not None and not trees
    top = git_top(ctx, ctx.ports.files.realpath(folder)) if from_top else folder
    targets = _folders(ctx, [top, *trees], root)
    guarded = unread_diff_refused(ctx)
    if guarded and ctx.state._judging and stdin is not None and ("-" in files or all(f == "-" for f in files)):
        deny(UNREAD_DIFF)
    strict = strict or (guarded and diff_folder_strict(ctx, targets))
    if guarded and process:
        deny("git apply or git am with a process substitution: the guard cannot see what it reads or writes; use "
             "git apply FILE or git am FILE")
    if strict and None in targets:
        hidden = hidden_c or (root if unplaced_word(root) else "")
        deny("git apply or git am in an unknown folder" + (f" `{hidden}`" if hidden else "")
             + "; run it from a literal folder (cd <folder> && ..., or git -C <folder>)")
    strip = _strip(p, strict or guarded)
    if strip is None:
        return
    writes = _writes(ctx, files, folder, stdin, root, strip, strict, guarded)
    if judge is None:
        judge = partial(check_write, ctx)
    for base in [top, *(t for t in work if t is not None)]:
        for w in _targets(writes, base, strict, guarded):
            judge(w, base, "git apply", literal=True)
