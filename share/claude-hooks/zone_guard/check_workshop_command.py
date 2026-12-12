from zone_guard.check_git import check_git
from zone_guard.config import PKG_ROUTE
from zone_guard.deny import deny
from zone_guard.docs_files_refusal import docs_files_refusal
from zone_guard.path_args import path_args
from zone_guard.workshop_refusal import workshop_refusal
from zone_guard.workshop_word_paths import workshop_word_paths


def _targets(words, cwd):
    for word in words:
        yield from workshop_word_paths(word, cwd, git=False, destructive=True)


def check_workshop_command(cmd: str, args: list[str], cwd: str | None) -> None:
    if cmd == "git":
        check_git(args, cwd, workshop_only=True)
        return
    if cmd not in ("rm", "rmdir", "unlink", "mv"):
        return
    words = path_args(args)
    for path in _targets(words[:-1] if cmd == "mv" else words, cwd):
        why = workshop_refusal(path, destructive=True) or docs_files_refusal(path, destructive=True)
        if why:
            deny(f"{PKG_ROUTE}{cmd} {why}")
