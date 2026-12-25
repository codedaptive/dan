import re

from dan.hooks.zone_guard.shell_rewrites import shell_rewrites

PROGRAM_KEYS = (
    r"^(core\.(hookspath|fsmonitor|editor|sshcommand|askpass|gitproxy|alternaterefscommand|pager)|"
    r"pager\..*|man\.(viewer|.*\.(cmd|path))|help\.browser|"
    r"sequence\.editor|ssh\.variant|gpg\..*|(commit|push)\.gpgsign|filter\..*\.(clean|smudge|process)|"
    r"diff\.(external|.*\.(textconv|command))|credential\.(.*\.)?helper|protocol\..*\.allow|"
    r"trailer\..*\.(command|cmd)|push\.recursesubmodules|remote\..*\.(uploadpack|receivepack)|"
    r"include\.path|includeif\..*\.path)$")


def program_key(key: str) -> bool:
    return shell_rewrites(key) or bool(re.fullmatch(PROGRAM_KEYS, key.strip(), re.IGNORECASE))
