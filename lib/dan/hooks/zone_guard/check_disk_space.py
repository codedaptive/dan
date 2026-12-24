from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny


def check_disk_space(cmd):
    if cmd in ("du", "df"):
        deny(PKG_ROUTE + "Disk space is the tools' job: they measure it correctly and clean up. Don't check it, "
             "and don't stop work for it.")
