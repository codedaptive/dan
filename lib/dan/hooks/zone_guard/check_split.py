import shlex

from dan.hooks.words.deny import deny
from dan.hooks.words.joined_line import joined_line
from dan.hooks.zone_guard.empty_su_split import empty_su_split
from dan.hooks.zone_guard.prefix_folder import prefix_folder
from dan.hooks.zone_guard.refuse_blank_split import refuse_blank_split
from dan.hooks.zone_guard.rewritten_stdin import rewritten_stdin
from dan.hooks.zone_guard.stdin_shell_refusal import STDIN_SHELL_REFUSAL


def check_split(ctx, prefix: list[str], words: list[str], cwd: str | None, packages_only: bool,
                envs: dict[str, str], shell_vars: dict[str, str], stdin: object, process: bool,
                passed: dict[str, str]) -> None:
    if stdin is not None and empty_su_split(envs[" split"], prefix):
        deny(STDIN_SHELL_REFUSAL)
    if not words and not envs[" split"].strip():
        refuse_blank_split(ctx, prefix, envs)
    if " unfed" in envs and not rewritten_stdin(shlex.split(envs[" split"])):
        stdin = None
    here = prefix_folder(ctx, envs.get(" cwd"), cwd, prefix)
    for line in (envs[" split"], envs.get(" shell")):
        if line is not None:
            ctx.check_command(ctx, joined_line(line, words), here, packages_only, shell_vars, stdin,
                              process, passed, literal=" env_split" in envs, rejoined=" reparsed" not in envs)
