from dan.zone.is_repo_root import is_repo_root
from dan.zone.jin_team import jin_team
from dan.zone.storage import is_dir
from dan.zone.usage_error import usage_error


def cmd_kit_crates(args: list[str], *, ports) -> int:
    """Print the crate and package folders tracked beneath a folder, one per line, parents first. Print nothing for
    the current folder itself, for a path that is not a folder, or on a ccjin team."""
    if len(args) != 1:
        usage_error("usage: zone-tool kit-crates <DIR>")
    if (is_repo_root(ports.cwd, args[0], ports=ports) or not is_dir(ports.cwd / args[0], ports=ports)
            or jin_team(ports.env, ports=ports)):
        return 0
    from dan.paths.kit_crates import kit_crates
    for folder in kit_crates(args[0], ports.git.files(str(ports.cwd))):
        print(folder)
    return 0
