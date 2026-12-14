from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny


def check_disk_space(cmd):
    """Refuses du and df (cmd: the command's base name). Bob's ruling: disk space is the tools' job, so no session
    checks it or stops work for it. PKG_ROUTE makes every session print the refusal as "Zone guard: <text>"
    (mode_pretool._refusal_text, mode_packages)."""
    if cmd in ("du", "df"):
        deny(PKG_ROUTE + "Disk space is the tools' job: they measure it correctly and clean up. Don't check it, "
             "and don't stop work for it.")
