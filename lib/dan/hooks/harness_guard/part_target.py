from functools import partial
import os
import re
from collections import ChainMap

from dan.hooks.words.archive_outputs import archive_outputs
from dan.hooks.words.command_words import command_words
from dan.hooks.words.git_folder import git_folder
from dan.hooks.harness_guard.echo_only import echo_only
from dan.hooks.harness_guard.edit_script import edit_script
from dan.hooks.harness_guard.git_writes import git_writes
from dan.hooks.harness_guard.line_target import line_target
from dan.hooks.harness_guard.literal_text import literal_text
from dan.hooks.harness_guard.placed import placed
from dan.hooks.harness_guard.prefix_readings import prefix_readings
from dan.hooks.harness_guard.read_only_program import read_only_program
from dan.hooks.harness_guard.resolve import resolve
from dan.hooks.harness_guard.sed_blind_scripts import sed_blind_scripts
from dan.hooks.harness_guard.unknown import unknown
from dan.hooks.harness_guard.unquoted_value import unquoted_value
from dan.hooks.words.redirects import redirects
from dan.hooks.words.shell_value import shell_value
from dan.hooks.words.tar_targets import tar_targets

_DEVICES = ("/dev/", "/proc/")
_WRITES = re.compile(r"(?<![^\s;&|(])(?:(?P<ln>ln)|tee|cp|mv|rm|rmdir|install|touch|mkdir|chmod|truncate|"
                     r"sudoedit|sed\s+(?:-[a-zA-Z]*\s+)*-i|perl\s+-[a-z]*i)(?=\s|$)")
_HEREDOC = re.compile(r"\d*<<(?!<)-?\S*")
_PATHS = re.compile(r"""(?:^|[\s='"(>])((?:~|/)[^\s'";|&<>()]+)""")
_TOOLS = {"codeteam", "codeteam2", "codeteam-land", "watch-agent", "zone-tool", "codeteam-slot", "codeteam-statusline",
         "make", "cd"}


def part_target(ctx, words, folder, roots, exported, *, piped: bool = True):
    """What one part of a Bash command writes in the harness, as harness-guard.py's header says, or None: (word,
    True) for a harness path it writes, (word, False) for a word or folder it writes to that the guard cannot know
    (unknown), which may name the harness. Its words expand from `exported` (earlier assignments and exports)
    over the hook's environment. Either shell's reading of prefixes and braces (prefix_readings) can refuse.
    Each file a redirect writes is checked against
    `folder`, where the part runs (as folder_step follows the cds), whatever it runs; then each line an `env -S`, a `sudo -s` or a runner
    strip_prefix reads (xargs, find -exec, flock, watch, ...) hands on, run in the part's folder (_run_folder: its env -C or sudo -D folder, if any), its command substitutions judged too (line_target); then the program's own writes (_plain_target),
    its variables being its VAR=value prefixes over `exported`. A redirect's file, a write verb's word, a tar's folder
    or a git archive's output that cannot be known (unknown) refuses the write, and in a folder the guard cannot
    know every write it reads is refused. The words of a codeteam tool or of make (_TOOLS) are how a team uses the
    harness, never writes. Echo and printf text is data when stdout goes to a file and the part is not `piped` to
    another command. Otherwise their words may reach a shell and are placed as _written says. A stdout write
    redirect makes a non-git part a write. Git is judged by its archive output or, for writes like commit, add or
    push, by its -C folder (git_folder) and the trees git_globals finds. An unknown tree refuses the write. The
    program a part runs is not what it writes: `uv pip install --python <venv>/bin/python` writes into the venv
    (aimodel #4644)."""
    variables = ChainMap(exported, ctx.env)
    return next((t for expanded in prefix_readings(words, variables)
                 if (t := _reading_target(ctx, expanded, words, folder, roots, exported, piped))), None)


def _reading_target(ctx, expanded, words, folder, roots, exported, piped):
    """What the part `words` writes in the harness read as `expanded` (one of prefix_readings), as part_target
    says, or None. The lines it hands on are read from its words as protected and in their real characters too, since
    a runner matches its placeholder as the shell gave it (`xargs -I{} sh -c 'rm {}'`); either can refuse."""
    plain, targets = redirects(expanded)
    real_lines = command_words([literal_text(w) for w in plain])[3]
    envs, plain, cwd, lines = command_words(plain)
    lines += [line for line in real_lines if line not in lines]
    here = _run_folder(ctx, cwd, folder, ChainMap(exported, ctx.env))
    envs = {**exported, **{name: unquoted_value(value) for name, value in envs.items()}}
    hit = (next(filter(None, ((t, False) if unknown(t) else placed(ctx, t, roots, folder) for t in targets)), None)
           or line_target(ctx, lines, here, roots, envs, partial(part_target, ctx)))
    if hit:
        return hit
    echo = echo_only(plain, words)
    if echo and _stdout_file(ctx, expanded, folder, piped):
        return None
    return _plain_target(ctx, plain, words, here, roots, envs, echo)


def _run_folder(ctx, cwd, folder, variables):
    """The folder a part runs in: `folder`, or its env -C / sudo -D folder `cwd` resolved against it, cwd expanded from
    `variables` (sudo -i gives `$HOME`), not the part's own prefixes. An unknown `folder` stays so, and a cwd
    shell_value cannot know is returned as written, before `$X/..` could be normalised to a known folder."""
    if cwd is None or unknown(folder):
        return folder
    value = shell_value(cwd, variables)
    return cwd if value is None else resolve(ctx, value, folder)


def _plain_target(ctx, plain, words, folder, roots, envs, echo):
    """What the program a part runs writes in the harness, as part_target says, from its plain words `plain` (its
    `words` read for a stdout redirect), or None."""
    if not plain or os.path.basename(plain[0]) in _TOOLS:
        return None
    where = git_folder(plain, folder, partial(resolve, ctx))
    wrote, trees, blind = git_writes(ctx, plain, where, envs)
    if blind:
        return blind[0], False
    redirected = os.path.basename(plain[0]) != "git" and any(map(_stdout_write, words))
    named = archive_outputs(plain) + tar_targets(plain, where, partial(resolve, ctx))
    body = any(map(_HEREDOC.fullmatch, words))
    strict, loose = _written(plain, where, redirected or wrote, trees, echo, body)
    return (next(((p, False) for p in named + strict if unknown(p)), None)
            or next(filter(None, (placed(ctx, p, roots, where) for p in named + strict + loose)), None))


def _stdout_file(ctx, words, folder, piped):
    if piped:
        return False
    for i in range(len(words) - 1, -1, -1):
        word = words[i]
        if _stdout_write(word):
            targets = redirects(words[i:i + 2])[1]
            return (bool(targets) and not targets[0].startswith(_DEVICES)
                    and not resolve(ctx, targets[0], folder).startswith(_DEVICES))
        if word.startswith((">&", "1>&", "1<&")):
            return False
    return False


def _stdout_write(word):
    """Whether `word` can write stdout to a file, given a file operand if it has none glued on."""
    return (word[:1] == ">" or word[:2] in ("1>", "&>")) and bool(redirects([word, "file"])[1])


def _written(plain, where, lands_here, trees, echo, body):
    """The words a part writes to, in the order a refusal should name them, as (strict, loose): one of `strict` that
    cannot be known refuses the write; `loose` are only placed. ([], []) when it writes nothing. A part writes when
    `lands_here` (a stdout write redirect in a part that is not git, or a git write) or a write verb names its words
    (_WRITES, unless its program reads in normal use, read_only_program, and no here-document feeds it, `body`; or a
    sed or perl editing in place, edit_script). Then its absolute or `~` paths and its relative words that are not options
    (resolved against `where`) are its targets. The folder it runs in is one too when the write lands there whatever
    the arguments: a redirected part, whose program may write anywhere it runs (unzip, curl -o), a git write, or an
    `ln` given one target, which links into it. A git write's `trees` (git_writes) are targets as well. Without a
    write verb every target, the folder included, is loose: a commit message is no file. For echo and printf (`echo`,
    echo_only) their absolute or `~` paths and their relative words are loose, never their folder: an echo's text is
    no file, but a path in it may reach a shell (`echo 'rm x' | sh`). In a folder the guard cannot know (unknown)
    only the absolute and `~` paths are, since placed() refuses any word there. A sed's or perl's script is not among
    its argument words: the script word itself and its absolute or `~` text are loose, and, when a write verb names
    the part, a sed script that may write or run what the guard cannot read (sed_blind_scripts) is strict."""
    in_place, scripts = edit_script(plain)
    writes = [] if read_only_program(plain) and not body else list(_WRITES.finditer(" ".join(plain)))
    if not (writes or in_place or lands_here):
        return [], []
    rest = [w for i, w in enumerate(plain[1:], 1) if i not in scripts]
    paths = [m.group(1) for m in _PATHS.finditer(" ".join(rest))]
    args = [w for w in rest if not w.startswith("-")]
    if echo:
        return [], paths if unknown(where) else paths + args
    here = [where] if lands_here or any(m["ln"] and len(args) == 1 for m in writes) else []
    found = paths + here + trees + args + sed_blind_scripts(plain, scripts)
    script_words = [plain[i] for i in sorted(scripts)]
    script = [m.group(1) for m in _PATHS.finditer(" ".join(script_words))] + script_words
    return (found, script) if writes or in_place else ([], found + script)
