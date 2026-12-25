from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.ssh_local_command import ssh_local_command
from dan.hooks.zone_guard.ssh_local_refusal import SSH_LOCAL_REFUSAL
from dan.hooks.zone_guard.stdin_shell_refusal import STDIN_SHELL_REFUSAL


def refuse_ssh_local(ctx, cmd: str, words: list[str], stdin: object) -> None:
    """Refuses an ssh command that runs a local command (ssh_local_command), as a shell reading stdin when fed."""
    fed = stdin is not None
    if ssh_local_command(ctx, cmd, words, fed=fed):
        deny(STDIN_SHELL_REFUSAL if fed else SSH_LOCAL_REFUSAL)
